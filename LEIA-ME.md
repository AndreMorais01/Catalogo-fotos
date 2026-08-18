# Catálogo de fotos dos produtos

Sobe a foto uma vez, marca a categoria e reaproveita toda vez que um cliente pedir.

## O que ele faz

- **Login por senha** — você e a equipe usam a mesma senha. Ninguém de fora entra.
- **Envio de várias fotos de uma vez**, pelo celular (câmera ou galeria) ou pelo computador (arrastando os arquivos).
- **Três versões de cada foto, geradas sozinhas**: o arquivo original guardado, uma versão web de 1800px (leve, ideal pro WhatsApp) e uma miniatura para a galeria carregar rápido.
- **Categorias** com contagem, filtro e busca.
- **Link direto por foto** — endereço secreto, o cliente abre sem senha e não enxerga o resto do catálogo.
- **Link de seleção** — marca as fotos que o cliente pediu, aperta **Criar link** e sai um endereço só. O cliente abre no navegador, amplia, salva uma a uma ou baixa todas. Tem botão para abrir direto no WhatsApp.
- **Histórico de links** em `/links`: cada link continua valendo, dá para reenviar ao mesmo cliente ou desativar.

## Rodar no seu computador (Windows)

Abra o PowerShell na pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SENHA = "a-senha-que-voce-quiser"
uvicorn main:app --reload
```

Abra <http://127.0.0.1:8000> no navegador.

Para testar do celular na mesma rede Wi-Fi, suba assim e acesse pelo IP do computador:

```powershell
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Publicar no Railway

1. Suba a pasta para um repositório no GitHub.
2. No Railway: **New Project → Deploy from GitHub repo**.
3. Em **Variables**, crie:
   - `SENHA` — a senha da equipe
   - `CHAVE_SESSAO` — um texto longo e aleatório (assina os cookies de login)
   - `DATA_DIR` — `/data`
4. **Importante:** em **Settings → Volumes**, crie um volume montado em `/data`. Sem isso as fotos somem a cada novo deploy, porque o disco do container é temporário.

O `Procfile` já traz o comando de subida, então o Railway não precisa de mais nada.

## Como fica o dia a dia

Cliente pede as fotos de canela, cravo e anis → você abre o site no celular, marca as três, aperta **Criar link**, escreve o nome do cliente e toca em **Abrir no WhatsApp**. Ele recebe um endereço só e vê as três fotos.

Para uma foto só, o botão **Copiar link** dentro do cartão resolve mais rápido.

## Estrutura dos arquivos

```
main.py              todo o servidor: rotas, banco e processamento das imagens
templates/           as três telas (login, galeria, envio)
static/estilo.css    visual
static/app.js        seleção múltipla, cópia de links, compartilhamento
dados/               criada sozinha: banco SQLite + as três pastas de imagens
```

## Configuração

| Variável | Para que serve | Padrão |
|---|---|---|
| `SENHA` | senha de acesso | `troque-esta-senha` |
| `CHAVE_SESSAO` | assina o cookie de login | chave insegura de teste |
| `DATA_DIR` | onde ficam banco e imagens | `./dados` |
| `MARCA` | nome que aparece no topo e na página do cliente | `Catálogo` |

Troque `SENHA` e `CHAVE_SESSAO` antes de colocar no ar.
