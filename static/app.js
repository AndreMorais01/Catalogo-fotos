(() => {
  const selecionadas = new Set();

  const bandeja = document.getElementById("bandeja");
  const contador = document.getElementById("bandeja-num");
  const campos = document.getElementById("bandeja-campos");
  const aviso = document.getElementById("aviso");

  function mostrarAviso(texto) {
    if (!aviso) return;
    aviso.textContent = texto;
    aviso.classList.add("aviso--visivel");
    clearTimeout(aviso._tempo);
    aviso._tempo = setTimeout(() => aviso.classList.remove("aviso--visivel"), 2200);
  }

  function linkDe(token) {
    return `${location.origin}/foto/${token}.jpg`;
  }

  function atualizarBandeja() {
    if (!bandeja) return;
    contador.textContent = selecionadas.size;
    bandeja.classList.toggle("bandeja--aberta", selecionadas.size > 0);
    campos.innerHTML = "";
    selecionadas.forEach((token) => {
      const campo = document.createElement("input");
      campo.type = "hidden";
      campo.name = "tokens";
      campo.value = token;
      campos.appendChild(campo);
    });
  }

  // Selecionar fotos
  document.querySelectorAll(".cartao__marcar").forEach((botao) => {
    botao.addEventListener("click", () => {
      const cartao = botao.closest(".cartao");
      const token = cartao.dataset.token;
      if (selecionadas.has(token)) {
        selecionadas.delete(token);
        cartao.classList.remove("cartao--marcado");
      } else {
        selecionadas.add(token);
        cartao.classList.add("cartao--marcado");
      }
      atualizarBandeja();
    });
  });

  // Copiar link de uma foto
  document.querySelectorAll("[data-copiar]").forEach((botao) => {
    botao.addEventListener("click", async () => {
      await navigator.clipboard.writeText(linkDe(botao.dataset.copiar));
      mostrarAviso("Link copiado");
    });
  });

  // Copiar link de uma coleção (página de links)
  document.querySelectorAll("[data-copiar-link]").forEach((botao) => {
    botao.addEventListener("click", async () => {
      await navigator.clipboard.writeText(location.origin + botao.dataset.copiarLink);
      mostrarAviso("Link copiado");
    });
  });

  // Editar
  document.querySelectorAll("[data-editar]").forEach((botao) => {
    botao.addEventListener("click", () => {
      document.getElementById(`editor-${botao.dataset.editar}`)?.showModal();
    });
  });
  document.querySelectorAll("[data-fechar]").forEach((botao) => {
    botao.addEventListener("click", () => botao.closest("dialog")?.close());
  });

  // Ações da bandeja
  document.getElementById("limpar-selecao")?.addEventListener("click", () => {
    selecionadas.clear();
    document.querySelectorAll(".cartao--marcado").forEach((c) => c.classList.remove("cartao--marcado"));
    atualizarBandeja();
  });

  // Criar um link só com as fotos selecionadas
  const modal = document.getElementById("pronto");
  document.getElementById("criar-link")?.addEventListener("click", async () => {
    if (!selecionadas.size) return;
    const titulo = prompt("Para quem é? (aparece no topo da página do cliente)", "") ?? "";
    const dados = new FormData();
    selecionadas.forEach((token) => dados.append("tokens", token));
    dados.append("titulo", titulo);
    try {
      const resposta = await fetch("/colecao", { method: "POST", body: dados });
      if (!resposta.ok) throw new Error("falhou");
      const { url, total } = await resposta.json();
      document.getElementById("pronto-url").value = url;
      document.getElementById("pronto-total").textContent = total;
      document.getElementById("pronto-whatsapp").href =
        `https://wa.me/?text=${encodeURIComponent((titulo ? titulo + " — " : "") + url)}`;
      try { await navigator.clipboard.writeText(url); } catch (e) {}
      modal.showModal();
    } catch (erro) {
      mostrarAviso("Não deu para criar o link. Tente de novo.");
    }
  });

  document.getElementById("pronto-copiar")?.addEventListener("click", async () => {
    const campo = document.getElementById("pronto-url");
    await navigator.clipboard.writeText(campo.value);
    mostrarAviso("Link copiado");
  });

  // Compartilhar os arquivos direto (celular)
  const botaoCompartilhar = document.getElementById("compartilhar");
  if (botaoCompartilhar && navigator.canShare && navigator.canShare({ files: [new File([""], "t.jpg")] })) {
    botaoCompartilhar.hidden = false;
    botaoCompartilhar.addEventListener("click", async () => {
      try {
        const arquivos = await Promise.all(
          [...selecionadas].map(async (token) => {
            const resposta = await fetch(linkDe(token));
            const blob = await resposta.blob();
            const cartao = document.querySelector(`.cartao[data-token="${token}"]`);
            const nome = (cartao?.dataset.nome || token).replace(/[^\w -]/g, "").trim() || token;
            return new File([blob], `${nome}.jpg`, { type: "image/jpeg" });
          })
        );
        await navigator.share({ files: arquivos });
      } catch (erro) {
        if (erro.name !== "AbortError") mostrarAviso("Não foi possível compartilhar");
      }
    });
  }

  // Tela de envio: pré-visualização e arrastar
  const entrada = document.getElementById("arquivos");
  const solta = document.getElementById("solta");
  const previa = document.getElementById("previa");

  function desenharPrevia(arquivos) {
    previa.innerHTML = "";
    [...arquivos].slice(0, 24).forEach((arquivo) => {
      const img = document.createElement("img");
      img.src = URL.createObjectURL(arquivo);
      img.alt = arquivo.name;
      previa.appendChild(img);
    });
    solta.querySelector(".solta__titulo").textContent =
      arquivos.length === 1 ? "1 foto escolhida" : `${arquivos.length} fotos escolhidas`;
  }

  if (entrada && solta && previa) {
    entrada.addEventListener("change", () => desenharPrevia(entrada.files));

    ["dragenter", "dragover"].forEach((evento) =>
      solta.addEventListener(evento, (e) => {
        e.preventDefault();
        solta.classList.add("solta--ativa");
      })
    );
    ["dragleave", "drop"].forEach((evento) =>
      solta.addEventListener(evento, (e) => {
        e.preventDefault();
        solta.classList.remove("solta--ativa");
      })
    );
    solta.addEventListener("drop", (e) => {
      entrada.files = e.dataTransfer.files;
      desenharPrevia(entrada.files);
    });

    document.getElementById("form-enviar")?.addEventListener("submit", (e) => {
      const botao = document.getElementById("botao-enviar");
      botao.disabled = true;
      botao.textContent = "Enviando…";
    });
  }
})();
