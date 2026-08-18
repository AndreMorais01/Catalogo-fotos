"""
Catálogo de fotos dos produtos.

Sobe a foto uma vez, marca a categoria e reaproveita sempre que um cliente pedir.
Rode com:  uvicorn main:app --reload
"""

import io
import os
import re
import secrets
import sqlite3
import unicodedata
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageOps
from starlette.middleware.sessions import SessionMiddleware

# --------------------------------------------------------------------------
# Configuração
# --------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "dados"))
SENHA = os.getenv("SENHA", "troque-esta-senha")
CHAVE_SESSAO = os.getenv("CHAVE_SESSAO", "chave-insegura-so-para-testar-local")

PASTA_ORIGINAIS = DATA_DIR / "originais"
PASTA_WEB = DATA_DIR / "web"
PASTA_MINIATURAS = DATA_DIR / "miniaturas"
BANCO = DATA_DIR / "catalogo.db"

LADO_MAX_WEB = 1800
LADO_MAX_MINIATURA = 500
EXTENSOES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff"}

for pasta in (PASTA_ORIGINAIS, PASTA_WEB, PASTA_MINIATURAS):
    pasta.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------
# Banco de dados
# --------------------------------------------------------------------------

def conectar() -> sqlite3.Connection:
    con = sqlite3.connect(BANCO)
    con.row_factory = sqlite3.Row
    return con


def criar_tabelas() -> None:
    with closing(conectar()) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS fotos (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                token      TEXT    NOT NULL UNIQUE,
                nome       TEXT    NOT NULL DEFAULT '',
                categoria  TEXT    NOT NULL DEFAULT 'Sem categoria',
                extensao   TEXT    NOT NULL DEFAULT '.jpg',
                criado_em  TEXT    NOT NULL
            )
            """
        )
        con.execute("CREATE INDEX IF NOT EXISTS idx_categoria ON fotos (categoria)")
        con.commit()


criar_tabelas()


# --------------------------------------------------------------------------
# Aplicação
# --------------------------------------------------------------------------

app = FastAPI(title="Catálogo de fotos")
app.add_middleware(SessionMiddleware, secret_key=CHAVE_SESSAO, max_age=60 * 60 * 24 * 30)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def exigir_login(request: Request) -> bool:
    if not request.session.get("autenticado"):
        raise HTTPException(status_code=307, headers={"Location": "/entrar"})
    return True


@app.exception_handler(HTTPException)
async def redirecionar_para_login(request: Request, exc: HTTPException):
    if exc.status_code == 307 and "Location" in (exc.headers or {}):
        return RedirectResponse(exc.headers["Location"], status_code=303)
    return HTMLResponse(f"<h1>{exc.status_code}</h1><p>{exc.detail}</p>", status_code=exc.status_code)


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------

def limpar_nome(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^\w\s.-]", "", texto).strip()
    return re.sub(r"[\s_]+", "-", texto).lower() or "foto"


def redimensionar(imagem: Image.Image, lado_max: int) -> Image.Image:
    copia = imagem.copy()
    copia.thumbnail((lado_max, lado_max), Image.LANCZOS)
    return copia


def processar_upload(arquivo: UploadFile, categoria: str) -> str | None:
    """Salva original, versão web e miniatura. Devolve o token da foto."""
    extensao = Path(arquivo.filename or "").suffix.lower()
    if extensao not in EXTENSOES:
        return None

    dados = arquivo.file.read()
    if not dados:
        return None

    try:
        imagem = Image.open(io.BytesIO(dados))
        imagem = ImageOps.exif_transpose(imagem)
        if imagem.mode not in ("RGB", "L"):
            imagem = imagem.convert("RGB")
    except Exception:
        return None

    token = secrets.token_urlsafe(12)
    (PASTA_ORIGINAIS / f"{token}{extensao}").write_bytes(dados)
    redimensionar(imagem, LADO_MAX_WEB).save(PASTA_WEB / f"{token}.jpg", "JPEG", quality=88, optimize=True)
    redimensionar(imagem, LADO_MAX_MINIATURA).save(
        PASTA_MINIATURAS / f"{token}.jpg", "JPEG", quality=80, optimize=True
    )

    nome = Path(arquivo.filename or "foto").stem.replace("_", " ").replace("-", " ").strip()
    with closing(conectar()) as con:
        con.execute(
            "INSERT INTO fotos (token, nome, categoria, extensao, criado_em) VALUES (?, ?, ?, ?, ?)",
            (token, nome[:120], categoria.strip() or "Sem categoria", extensao,
             datetime.now().isoformat(timespec="seconds")),
        )
        con.commit()
    return token


def listar_categorias() -> list[sqlite3.Row]:
    with closing(conectar()) as con:
        return con.execute(
            "SELECT categoria, COUNT(*) AS total FROM fotos GROUP BY categoria ORDER BY categoria"
        ).fetchall()


def buscar_foto(token: str) -> sqlite3.Row:
    with closing(conectar()) as con:
        foto = con.execute("SELECT * FROM fotos WHERE token = ?", (token,)).fetchone()
    if foto is None:
        raise HTTPException(404, "Foto não encontrada")
    return foto


# --------------------------------------------------------------------------
# Entrar e sair
# --------------------------------------------------------------------------

@app.get("/entrar", response_class=HTMLResponse)
def tela_entrar(request: Request):
    return templates.TemplateResponse(request, "login.html", {"erro": None})


@app.post("/entrar")
def fazer_login(request: Request, senha: str = Form(...)):
    if secrets.compare_digest(senha, SENHA):
        request.session["autenticado"] = True
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request, "login.html", {"erro": "Senha incorreta. Tente de novo."}, status_code=401
    )


@app.get("/sair")
def sair(request: Request):
    request.session.clear()
    return RedirectResponse("/entrar", status_code=303)


# --------------------------------------------------------------------------
# Galeria
# --------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def galeria(request: Request, categoria: str = "", q: str = "", _=Depends(exigir_login)):
    sql = "SELECT * FROM fotos WHERE 1=1"
    parametros: list = []
    if categoria:
        sql += " AND categoria = ?"
        parametros.append(categoria)
    if q:
        sql += " AND (nome LIKE ? OR categoria LIKE ?)"
        parametros += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY id DESC"

    with closing(conectar()) as con:
        fotos = con.execute(sql, parametros).fetchall()
        total_geral = con.execute("SELECT COUNT(*) FROM fotos").fetchone()[0]

    return templates.TemplateResponse(
        request,
        "galeria.html",
        {
            "fotos": fotos,
            "categorias": listar_categorias(),
            "categoria_ativa": categoria,
            "busca": q,
            "total_geral": total_geral,
        },
    )


@app.get("/enviar", response_class=HTMLResponse)
def tela_enviar(request: Request, _=Depends(exigir_login)):
    return templates.TemplateResponse(
        request, "enviar.html", {"categorias": listar_categorias()}
    )


@app.post("/enviar")
async def receber_fotos(
    request: Request,
    categoria: str = Form(""),
    categoria_nova: str = Form(""),
    arquivos: list[UploadFile] = File(...),
    _=Depends(exigir_login),
):
    escolhida = (categoria_nova.strip() or categoria.strip() or "Sem categoria")
    enviadas = sum(1 for arquivo in arquivos if processar_upload(arquivo, escolhida))
    request.session["aviso"] = f"{enviadas} foto(s) adicionadas em {escolhida}."
    return RedirectResponse(f"/?categoria={escolhida}", status_code=303)


@app.post("/foto/{token}/editar")
def editar_foto(token: str, nome: str = Form(""), categoria: str = Form(""), _=Depends(exigir_login)):
    buscar_foto(token)
    with closing(conectar()) as con:
        con.execute(
            "UPDATE fotos SET nome = ?, categoria = ? WHERE token = ?",
            (nome.strip()[:120], categoria.strip() or "Sem categoria", token),
        )
        con.commit()
    return RedirectResponse(request_referer(categoria), status_code=303)


def request_referer(categoria: str) -> str:
    return f"/?categoria={categoria}" if categoria else "/"


@app.post("/foto/{token}/excluir")
def excluir_foto(token: str, _=Depends(exigir_login)):
    foto = buscar_foto(token)
    for caminho in (
        PASTA_ORIGINAIS / f"{token}{foto['extensao']}",
        PASTA_WEB / f"{token}.jpg",
        PASTA_MINIATURAS / f"{token}.jpg",
    ):
        caminho.unlink(missing_ok=True)
    with closing(conectar()) as con:
        con.execute("DELETE FROM fotos WHERE token = ?", (token,))
        con.commit()
    return RedirectResponse("/", status_code=303)


# --------------------------------------------------------------------------
# Imagens (endereço secreto, abre sem senha — é o link que vai pro cliente)
# --------------------------------------------------------------------------

@app.get("/miniatura/{token}.jpg")
def miniatura(token: str):
    caminho = PASTA_MINIATURAS / f"{token}.jpg"
    if not caminho.exists():
        raise HTTPException(404, "Miniatura não encontrada")
    return FileResponse(caminho, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/foto/{token}.jpg")
def imagem_web(token: str):
    caminho = PASTA_WEB / f"{token}.jpg"
    if not caminho.exists():
        raise HTTPException(404, "Foto não encontrada")
    return FileResponse(caminho, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/baixar/{token}")
def baixar(token: str, original: int = 0):
    foto = buscar_foto(token)
    nome_base = limpar_nome(foto["nome"] or "foto")
    if original:
        caminho = PASTA_ORIGINAIS / f"{token}{foto['extensao']}"
        nome_arquivo = f"{nome_base}{foto['extensao']}"
    else:
        caminho = PASTA_WEB / f"{token}.jpg"
        nome_arquivo = f"{nome_base}.jpg"
    if not caminho.exists():
        raise HTTPException(404, "Arquivo não encontrado")
    return FileResponse(caminho, filename=nome_arquivo, media_type="application/octet-stream")


@app.post("/baixar-selecionadas")
def baixar_selecionadas(tokens: list[str] = Form(...), _=Depends(exigir_login)):
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as zip_arquivo:
        usados: set[str] = set()
        for token in tokens:
            caminho = PASTA_WEB / f"{token}.jpg"
            if not caminho.exists():
                continue
            foto = buscar_foto(token)
            nome = limpar_nome(foto["nome"] or token)
            arquivo = f"{nome}.jpg"
            contador = 2
            while arquivo in usados:
                arquivo = f"{nome}-{contador}.jpg"
                contador += 1
            usados.add(arquivo)
            zip_arquivo.write(caminho, arquivo)
    memoria.seek(0)
    hoje = datetime.now().strftime("%d-%m-%Y")
    return StreamingResponse(
        memoria,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="fotos-{hoje}.zip"'},
    )
