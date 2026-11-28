// Stardew Valley · Centro Comunitário
// Página que consome a API do Django usando fetch (sem recarregar a página).

const API_ITENS = "/api/itens/";
const API_PACOTES = "/api/pacotes/";

// Sprite de um item representativo de cada sala
const ICONES_SALA = {
    "": PASTA_INTERFACE + "bundle-green.png",
    crafts_room: PASTA_ITENS + "wood.png",
    pantry: PASTA_ITENS + "parsnip.png",
    fish_tank: PASTA_ITENS + "sunfish.png",
    boiler_room: PASTA_ITENS + "copper-bar.png",
    bulletin_board: PASTA_ITENS + "fried-egg.png",
    vault: PASTA_ITENS + "gold.png",
};
const NOMES_QUALIDADE = { normal: "Normal", prata: "Prata", ouro: "Ouro" };

// Estado da página
const filtros = { status: "todos", busca: "", estacao: "", categoria: "" };
let pacotes = [];        // pacotes com progresso, vindos de /api/pacotes/
let categorias = [];     // salas com progresso
let itens = [];          // itens já filtrados, vindos de /api/itens/

// Elementos
const elSalas = document.getElementById("salas");
const elPacotes = document.getElementById("pacotes");
const elContagem = document.getElementById("contagem-itens");
const formulario = document.getElementById("formulario");
const mensagem = document.getElementById("mensagem");
const aviso = document.getElementById("aviso");
const campoBundle = document.getElementById("campo-bundle");
const filtroCategoria = document.getElementById("filtro-categoria");


// ---------------------------------------------------------------------------
// Utilitários
// ---------------------------------------------------------------------------

function criar(tag, classe, texto) {
    const elemento = document.createElement(tag);
    if (classe) elemento.className = classe;
    if (texto !== undefined) elemento.textContent = texto; // textContent evita injeção de HTML
    return elemento;
}

let temporizadorAviso;
function mostrarAviso(texto, tipo = "sucesso") {
    aviso.textContent = texto;
    aviso.className = "aviso aviso-" + tipo;
    aviso.hidden = false;
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => { aviso.hidden = true; }, 3500);
}

// Lê a mensagem de erro devolvida pela API (sempre {"erro": "..."})
async function lerErro(resposta) {
    try {
        const dados = await resposta.json();
        return dados.erro || "Erro " + resposta.status;
    } catch {
        return "Erro " + resposta.status;
    }
}

function preencherBarra(barra, percentual) {
    barra.querySelector(".barra-preenchida").style.width = percentual + "%";
    barra.querySelector(".barra-texto").textContent = percentual + "%";
    barra.setAttribute("aria-valuenow", percentual);
}

function criarBarra(percentual, texto) {
    const barra = criar("div", "barra");
    barra.setAttribute("role", "progressbar");
    barra.setAttribute("aria-valuemin", "0");
    barra.setAttribute("aria-valuemax", "100");
    barra.append(criar("div", "barra-preenchida"), criar("span", "barra-texto"));
    preencherBarra(barra, percentual);
    if (texto) barra.querySelector(".barra-texto").textContent = texto;
    return barra;
}

function criarSprite(url, nome, classe) {
    const moldura = criar("div", classe);
    if (url) {
        const imagem = document.createElement("img");
        imagem.src = url;
        imagem.alt = nome;
        imagem.loading = "lazy";
        // Fallback se o arquivo não carregar
        imagem.onerror = () => moldura.replaceChildren(criar("span", "sem-imagem", "?"));
        moldura.append(imagem);
    } else {
        moldura.append(criar("span", "sem-imagem", "?"));
    }
    return moldura;
}


// ---------------------------------------------------------------------------
// GET: pacotes e progresso (dashboard e salas)
// ---------------------------------------------------------------------------

async function carregarPacotes() {
    const resposta = await fetch(API_PACOTES);
    if (!resposta.ok) throw new Error(await lerErro(resposta));
    const dados = await resposta.json();

    categorias = dados.categorias;
    pacotes = categorias.flatMap((categoria) => categoria.pacotes);

    mostrarResumo(dados.resumo);
    mostrarSalas();
    preencherSelects();
}

function mostrarResumo(resumo) {
    preencherBarra(document.getElementById("barra-geral"), resumo.progresso_geral);
    document.getElementById("stat-pacotes").textContent =
        resumo.pacotes_completos + "/" + resumo.total_pacotes;
    document.getElementById("stat-entregues").textContent = resumo.itens_entregues;
    document.getElementById("stat-coletados").textContent = resumo.itens_coletados;
    document.getElementById("stat-pendentes").textContent = resumo.itens_pendentes;
}

function mostrarSalas() {
    elSalas.replaceChildren();

    const todas = { codigo: "", nome: "Todas as salas", progresso: null };
    for (const categoria of [todas, ...categorias]) {
        const botao = criar("button", "sala");
        botao.type = "button";
        if (filtros.categoria === categoria.codigo) botao.classList.add("ativa");
        if (categoria.completa) botao.classList.add("completa");

        botao.append(criarSprite(ICONES_SALA[categoria.codigo], "", "sala-icone"));
        botao.append(criar("span", "sala-nome", categoria.nome));
        if (categoria.progresso !== null) {
            botao.append(criar("span", "sala-detalhe",
                categoria.pacotes_completos + "/" + categoria.total_pacotes + " pacotes"));
            botao.append(criarBarra(categoria.progresso));
        } else {
            botao.append(criar("span", "sala-detalhe", "Ver tudo"));
        }

        botao.onclick = () => {
            filtros.categoria = categoria.codigo;
            filtroCategoria.value = categoria.codigo;
            mostrarSalas();
            carregarItens();
        };
        elSalas.append(botao);
    }
}

function preencherSelects() {
    // Select de salas do filtro
    const salaAtual = filtroCategoria.value;
    filtroCategoria.replaceChildren(new Option("Todas", ""));
    for (const categoria of categorias) {
        filtroCategoria.append(new Option(categoria.nome, categoria.codigo));
    }
    filtroCategoria.value = salaAtual;

    // Select de pacotes do formulário (agrupado por sala)
    const pacoteAtual = campoBundle.value;
    campoBundle.replaceChildren(new Option("Selecione...", ""));
    for (const categoria of categorias) {
        const grupo = document.createElement("optgroup");
        grupo.label = categoria.nome;
        for (const pacote of categoria.pacotes) {
            grupo.append(new Option(pacote.nome, pacote.id));
        }
        campoBundle.append(grupo);
    }
    campoBundle.value = pacoteAtual;
}


// ---------------------------------------------------------------------------
// GET: itens (com os filtros na query string)
// ---------------------------------------------------------------------------

async function carregarItens() {
    const parametros = new URLSearchParams();
    for (const [chave, valor] of Object.entries(filtros)) {
        if (valor && valor !== "todos") parametros.set(chave, valor);
    }

    const resposta = await fetch(API_ITENS + "?" + parametros.toString());
    if (!resposta.ok) {
        mostrarAviso(await lerErro(resposta), "erro");
        return;
    }
    const dados = await resposta.json();
    itens = dados.itens;
    mostrarPacotes();
}

function mostrarPacotes() {
    elPacotes.replaceChildren();
    elContagem.textContent = "(" + itens.length + " itens)";

    // Agrupa os itens pelo id do pacote
    const porPacote = new Map();
    for (const item of itens) {
        if (!porPacote.has(item.bundle)) porPacote.set(item.bundle, []);
        porPacote.get(item.bundle).push(item);
    }

    const filtrando = filtros.status !== "todos" || filtros.busca || filtros.estacao;
    let exibidos = 0;

    for (const pacote of pacotes) {
        if (filtros.categoria && pacote.categoria !== filtros.categoria) continue;
        const itensDoPacote = porPacote.get(pacote.id) || [];
        // Com filtros ativos, esconde pacotes sem itens correspondentes
        if (filtrando && itensDoPacote.length === 0) continue;
        elPacotes.append(criarCartaoPacote(pacote, itensDoPacote));
        exibidos++;
    }

    if (exibidos === 0) {
        elPacotes.append(criar("p", "vazio", "Nenhum item encontrado com esses filtros."));
    }
}

function criarCartaoPacote(pacote, itensDoPacote) {
    const cartao = criar("article", "pacote");
    if (pacote.completo) cartao.classList.add("completo");

    const cabecalho = criar("header", "pacote-cabecalho");
    cabecalho.append(criarSprite(pacote.imagem_url, pacote.nome, "pacote-imagem"));

    const info = criar("div", "pacote-info");
    info.append(criar("h3", "pacote-nome", pacote.nome));
    info.append(criar("p", "pacote-sala", pacote.categoria_nome));
    if (pacote.recompensa) {
        info.append(criar("p", "pacote-recompensa", "Recompensa: " + pacote.recompensa));
    }
    cabecalho.append(info);

    const progresso = criar("div", "pacote-progresso");
    const regra = pacote.meta < pacote.total_itens
        ? "Entregue " + pacote.meta + " de " + pacote.total_itens
        : "Entregue todos";
    progresso.append(criar("span", "pacote-regra", regra));
    progresso.append(criarBarra(pacote.progresso, pacote.concluidos + "/" + pacote.meta));
    if (pacote.completo) progresso.append(criar("span", "selo", "✔ Completo"));
    cabecalho.append(progresso);
    cartao.append(cabecalho);

    const lista = criar("ul", "itens");
    if (itensDoPacote.length === 0) {
        lista.append(criar("li", "vazio", "Nenhum item cadastrado neste pacote."));
    }
    for (const item of itensDoPacote) {
        lista.append(criarCartaoItem(item));
    }
    cartao.append(lista);
    return cartao;
}

function criarCartaoItem(item) {
    const cartao = criar("li", "item");
    if (item.coletado) cartao.classList.add("coletado");
    if (item.entregue) cartao.classList.add("entregue");

    const slot = criarSprite(item.imagem_url, item.nome, "slot");
    if (item.quantidade_necessaria > 1) {
        slot.append(criar("span", "slot-quantidade", item.quantidade_necessaria.toLocaleString("pt-BR")));
    }
    if (item.qualidade === "ouro" || item.qualidade === "prata") {
        const estrela = document.createElement("img");
        estrela.className = "slot-qualidade";
        estrela.src = PASTA_INTERFACE + (item.qualidade === "ouro" ? "quality-gold.png" : "quality-silver.png");
        estrela.alt = "Qualidade " + NOMES_QUALIDADE[item.qualidade];
        slot.append(estrela);
    }
    cartao.append(slot);

    const detalhes = criar("div", "item-detalhes");
    detalhes.append(criar("h4", "item-nome", item.nome));
    const linha = criar("p", "item-meta");
    linha.append(criar("span", "etiqueta", "×" + item.quantidade_necessaria.toLocaleString("pt-BR")));
    if (item.qualidade !== "normal") {
        linha.append(criar("span", "etiqueta etiqueta-" + item.qualidade, NOMES_QUALIDADE[item.qualidade]));
    }
    linha.append(criar("span", "etiqueta etiqueta-estacao", item.estacao));
    detalhes.append(linha);
    if (item.localizacao) detalhes.append(criar("p", "item-local", item.localizacao));
    cartao.append(detalhes);

    const acoes = criar("div", "item-acoes");
    acoes.append(
        criarAlternador("Coletado", item.coletado, () => alterarEstado(item, "coletado")),
        criarAlternador("Entregue", item.entregue, () => alterarEstado(item, "entregue")),
    );
    const editar = criar("button", "botao-icone", "✎");
    editar.type = "button";
    editar.title = "Editar " + item.nome;
    editar.setAttribute("aria-label", "Editar " + item.nome);
    editar.onclick = () => iniciarEdicao(item);
    const excluir = criar("button", "botao-icone botao-excluir", "✕");
    excluir.type = "button";
    excluir.title = "Excluir " + item.nome;
    excluir.setAttribute("aria-label", "Excluir " + item.nome);
    excluir.onclick = () => excluirItem(item);
    acoes.append(editar, excluir);
    cartao.append(acoes);

    return cartao;
}

function criarAlternador(rotulo, marcado, aoClicar) {
    const botao = criar("button", "alternador" + (marcado ? " marcado" : ""));
    botao.type = "button";
    botao.setAttribute("aria-pressed", marcado ? "true" : "false");
    botao.append(criar("span", "caixa", marcado ? "✔" : ""), criar("span", "", rotulo));
    botao.onclick = aoClicar;
    return botao;
}


// ---------------------------------------------------------------------------
// PUT: marcar coletado / entregue (os dois campos são independentes)
// ---------------------------------------------------------------------------

async function alterarEstado(item, campo) {
    const resposta = await fetch(API_ITENS + item.id + "/", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [campo]: !item[campo] }),
    });
    if (resposta.status === 200) {
        await atualizarTudo();
    } else {
        mostrarAviso(await lerErro(resposta), "erro");
    }
}


// ---------------------------------------------------------------------------
// DELETE: excluir item
// ---------------------------------------------------------------------------

async function excluirItem(item) {
    if (!confirm('Excluir "' + item.nome + '" do pacote ' + item.bundle_nome + "?")) return;

    const resposta = await fetch(API_ITENS + item.id + "/", { method: "DELETE" });
    if (resposta.status === 204) {
        mostrarAviso(item.nome + " foi excluído.");
        if (document.getElementById("item-id").value === String(item.id)) cancelarEdicao();
        await atualizarTudo();
    } else {
        mostrarAviso(await lerErro(resposta), "erro");
    }
}


// ---------------------------------------------------------------------------
// POST (cadastrar) e PUT (editar) pelo formulário
// ---------------------------------------------------------------------------

function lerFormulario() {
    const estacoes = [...formulario.querySelectorAll('input[name="estacao"]:checked')]
        .map((caixa) => caixa.value);
    const quantidade = document.getElementById("campo-quantidade").value;
    return {
        nome: document.getElementById("campo-nome").value,
        bundle: campoBundle.value ? Number(campoBundle.value) : "",
        quantidade_necessaria: quantidade === "" ? "" : Number(quantidade),
        qualidade: document.getElementById("campo-qualidade").value,
        estacao: estacoes.length === 0 || estacoes.length === 4 ? "Todas" : estacoes.join(", "),
        localizacao: document.getElementById("campo-localizacao").value,
        imagem: document.getElementById("campo-imagem").value,
    };
}

formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault(); // não recarrega a página

    const id = document.getElementById("item-id").value;
    const editando = id !== "";
    const resposta = await fetch(editando ? API_ITENS + id + "/" : API_ITENS, {
        method: editando ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(lerFormulario()),
    });

    if (resposta.status === 201 || resposta.status === 200) {
        const item = await resposta.json();
        mensagem.textContent = "";
        mostrarAviso(editando ? item.nome + " foi atualizado." : item.nome + " foi cadastrado.");
        cancelarEdicao();
        await atualizarTudo();
    } else {
        // Mostra na página a mensagem de erro que veio da API
        mensagem.textContent = await lerErro(resposta);
    }
});

function iniciarEdicao(item) {
    document.getElementById("item-id").value = item.id;
    document.getElementById("campo-nome").value = item.nome;
    campoBundle.value = item.bundle;
    document.getElementById("campo-quantidade").value = item.quantidade_necessaria;
    document.getElementById("campo-qualidade").value = item.qualidade;
    document.getElementById("campo-localizacao").value = item.localizacao;
    document.getElementById("campo-imagem").value = item.imagem;
    for (const caixa of formulario.querySelectorAll('input[name="estacao"]')) {
        caixa.checked = item.estacao !== "Todas" && item.estacao.includes(caixa.value);
    }
    document.getElementById("titulo-formulario").textContent = "Editar item #" + item.id;
    document.getElementById("botao-salvar").textContent = "Salvar alterações";
    document.getElementById("botao-cancelar").hidden = false;
    mensagem.textContent = "";
    formulario.scrollIntoView({ behavior: "smooth", block: "start" });
    document.getElementById("campo-nome").focus({ preventScroll: true });
}

function cancelarEdicao() {
    formulario.reset();
    document.getElementById("item-id").value = "";
    document.getElementById("titulo-formulario").textContent = "Cadastrar item";
    document.getElementById("botao-salvar").textContent = "Cadastrar";
    document.getElementById("botao-cancelar").hidden = true;
    mensagem.textContent = "";
}

document.getElementById("botao-cancelar").onclick = cancelarEdicao;


// ---------------------------------------------------------------------------
// Filtros
// ---------------------------------------------------------------------------

for (const botao of document.querySelectorAll(".botao-filtro")) {
    botao.onclick = () => {
        filtros.status = botao.dataset.status;
        document.querySelectorAll(".botao-filtro").forEach((b) => b.classList.toggle("ativo", b === botao));
        carregarItens();
    };
}

let temporizadorBusca;
document.getElementById("filtro-busca").addEventListener("input", (evento) => {
    clearTimeout(temporizadorBusca);
    temporizadorBusca = setTimeout(() => {
        filtros.busca = evento.target.value.trim();
        carregarItens();
    }, 250);
});

document.getElementById("filtro-estacao").addEventListener("change", (evento) => {
    filtros.estacao = evento.target.value;
    carregarItens();
});

filtroCategoria.addEventListener("change", (evento) => {
    filtros.categoria = evento.target.value;
    mostrarSalas();
    carregarItens();
});


// ---------------------------------------------------------------------------
// Inicialização
// ---------------------------------------------------------------------------

async function atualizarTudo() {
    try {
        // Os pacotes são carregados antes, pois a lista de itens é agrupada por eles
        await carregarPacotes();
        await carregarItens();
    } catch (erro) {
        mostrarAviso("Não foi possível falar com a API: " + erro.message, "erro");
    }
}

atualizarTudo();
