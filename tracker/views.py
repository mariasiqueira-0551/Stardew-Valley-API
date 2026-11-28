import json

from django.contrib.staticfiles import finders
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.csrf import csrf_exempt

from .models import Bundle, Item

ESTACOES = ["Primavera", "Verão", "Outono", "Inverno", "Todas"]
QUALIDADES = [codigo for codigo, _ in Item.QUALIDADES]
CATEGORIAS = [codigo for codigo, _ in Bundle.CATEGORIAS]
CAMPOS_OBRIGATORIOS = ["nome", "bundle", "quantidade_necessaria"]


# ---------------------------------------------------------------------------
# Conversão para dicionário (o Django só converte dicionários/listas em JSON)
# ---------------------------------------------------------------------------

def url_da_imagem(pasta, arquivo):
    """Devolve a URL da imagem se o arquivo existir em static/, senão None."""
    if not arquivo:
        return None
    caminho = f"tracker/images/{pasta}/{arquivo}"
    if finders.find(caminho):
        return static(caminho)
    return None


def item_para_dict(item):
    return {
        "id": item.id,
        "nome": item.nome,
        "imagem": item.imagem,
        "imagem_url": url_da_imagem("items", item.imagem),
        "estacao": item.estacao,
        "localizacao": item.localizacao,
        "quantidade_necessaria": item.quantidade_necessaria,
        "qualidade": item.qualidade,
        "coletado": item.coletado,
        "entregue": item.entregue,
        "bundle": item.bundle.id,
        "bundle_nome": item.bundle.nome,
        "categoria": item.bundle.categoria,
        "categoria_nome": item.bundle.get_categoria_display(),
    }


# ---------------------------------------------------------------------------
# Validação dos dados recebidos no POST e no PUT
# ---------------------------------------------------------------------------

def converter_inteiro(valor):
    """Aceita 5 ou "5". Recusa textos, decimais e booleanos."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.strip().isdigit():
        return int(valor.strip())
    return None


def aplicar_dados(item, dados):
    """
    Valida os campos enviados e copia para o item (sem salvar).
    Devolve uma mensagem de erro ou None se estiver tudo certo.
    Campos que não foram enviados mantêm o valor atual.
    """
    if "nome" in dados:
        nome = dados["nome"]
        if not isinstance(nome, str) or not nome.strip():
            return "O campo nome deve ser um texto não vazio."
        if len(nome.strip()) > 100:
            return "O campo nome deve ter no máximo 100 caracteres."
        item.nome = nome.strip()

    if "bundle" in dados:
        bundle_id = converter_inteiro(dados["bundle"])
        if bundle_id is None:
            return "O campo bundle deve ser o id (número) de um pacote."
        try:
            item.bundle = Bundle.objects.get(id=bundle_id)
        except Bundle.DoesNotExist:
            return f"Não existe pacote com o id {bundle_id}."

    if "quantidade_necessaria" in dados:
        quantidade = converter_inteiro(dados["quantidade_necessaria"])
        if quantidade is None or quantidade < 1 or quantidade > 1000000:
            return "O campo quantidade_necessaria deve ser um número inteiro maior que zero."
        item.quantidade_necessaria = quantidade

    if "qualidade" in dados:
        if dados["qualidade"] not in QUALIDADES:
            return "O campo qualidade deve ser: " + ", ".join(QUALIDADES) + "."
        item.qualidade = dados["qualidade"]

    if "estacao" in dados:
        estacao = dados["estacao"]
        if not isinstance(estacao, str) or not estacao.strip():
            return "O campo estacao deve ser um texto não vazio."
        partes = [parte.strip() for parte in estacao.split(",")]
        for parte in partes:
            if parte not in ESTACOES:
                return "Estação inválida. Use: " + ", ".join(ESTACOES) + "."
        item.estacao = ", ".join(partes)

    for campo, limite in [("localizacao", 200), ("imagem", 100)]:
        if campo in dados:
            valor = dados[campo]
            if valor is None:
                valor = ""
            if not isinstance(valor, str):
                return f"O campo {campo} deve ser um texto."
            if len(valor) > limite:
                return f"O campo {campo} deve ter no máximo {limite} caracteres."
            setattr(item, campo, valor.strip())

    for campo in ["coletado", "entregue"]:
        if campo in dados:
            if not isinstance(dados[campo], bool):
                return f"O campo {campo} deve ser true ou false."
            setattr(item, campo, dados[campo])

    return None


def ler_json(request):
    """Lê o corpo da requisição. Devolve (dados, erro)."""
    try:
        dados = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, "JSON inválido."
    if not isinstance(dados, dict):
        return None, "O corpo da requisição deve ser um objeto JSON."
    return dados, None


# ---------------------------------------------------------------------------
# Rotas da API de itens (as cinco rotas obrigatórias)
# ---------------------------------------------------------------------------

@csrf_exempt
def itens(request):
    if request.method == "GET":
        consulta = Item.objects.select_related("bundle").all()

        # Filtros opcionais pela query string, ex.: /api/itens/?status=pendentes
        status = request.GET.get("status", "todos")
        if status == "pendentes":
            consulta = consulta.filter(entregue=False)
        elif status == "coletados":
            consulta = consulta.filter(coletado=True)
        elif status == "entregues":
            consulta = consulta.filter(entregue=True)
        elif status != "todos":
            return JsonResponse(
                {"erro": "Filtro status inválido. Use: todos, pendentes, coletados ou entregues."},
                status=400,
            )

        busca = request.GET.get("busca", "").strip()
        if busca:
            consulta = consulta.filter(nome__icontains=busca)

        estacao = request.GET.get("estacao", "").strip()
        if estacao:
            if estacao not in ESTACOES:
                return JsonResponse({"erro": "Filtro estacao inválido."}, status=400)
            # Itens disponíveis em todas as estações aparecem em qualquer filtro
            consulta = consulta.filter(Q(estacao__icontains=estacao) | Q(estacao="Todas"))

        categoria = request.GET.get("categoria", "").strip()
        if categoria:
            if categoria not in CATEGORIAS:
                return JsonResponse({"erro": "Filtro categoria inválido."}, status=400)
            consulta = consulta.filter(bundle__categoria=categoria)

        lista = []
        for item in consulta:
            lista.append(item_para_dict(item))
        return JsonResponse({"itens": lista, "total": len(lista)})

    if request.method == "POST":
        dados, erro = ler_json(request)
        if erro:
            return JsonResponse({"erro": erro}, status=400)

        for campo in CAMPOS_OBRIGATORIOS:
            if dados.get(campo) is None or dados.get(campo) == "":
                return JsonResponse(
                    {"erro": f"O campo {campo} é obrigatório."}, status=400
                )

        item = Item()
        erro = aplicar_dados(item, dados)
        if erro:
            return JsonResponse({"erro": erro}, status=400)

        item.save()
        return JsonResponse(item_para_dict(item), status=201)

    return JsonResponse({"erro": "Método não permitido."}, status=405)


@csrf_exempt
def item_detalhe(request, id):
    try:
        item = Item.objects.select_related("bundle").get(id=id)
    except Item.DoesNotExist:
        return JsonResponse({"erro": "Item não encontrado."}, status=404)

    if request.method == "GET":
        return JsonResponse(item_para_dict(item))

    if request.method == "PUT":
        dados, erro = ler_json(request)
        if erro:
            return JsonResponse({"erro": erro}, status=400)

        campos_aceitos = CAMPOS_OBRIGATORIOS + [
            "qualidade", "estacao", "localizacao", "imagem", "coletado", "entregue",
        ]
        if not any(campo in dados for campo in campos_aceitos):
            return JsonResponse(
                {"erro": "Nenhum campo válido foi enviado para alteração."}, status=400
            )

        erro = aplicar_dados(item, dados)
        if erro:
            return JsonResponse({"erro": erro}, status=400)

        item.save()
        return JsonResponse(item_para_dict(item))

    if request.method == "DELETE":
        item.delete()
        return HttpResponse(status=204)

    return JsonResponse({"erro": "Método não permitido."}, status=405)


# ---------------------------------------------------------------------------
# Rota auxiliar (somente leitura): pacotes e progresso calculado no banco
# ---------------------------------------------------------------------------

def progresso_do_pacote(bundle):
    itens_do_pacote = list(bundle.itens.all())
    total = len(itens_do_pacote)
    entregues = sum(1 for item in itens_do_pacote if item.entregue)
    coletados = sum(1 for item in itens_do_pacote if item.coletado)

    # Meta: quantos itens precisam ser entregues para concluir o pacote
    meta = total
    if bundle.itens_necessarios:
        meta = min(bundle.itens_necessarios, total)

    concluidos = min(entregues, meta)
    return {
        "id": bundle.id,
        "nome": bundle.nome,
        "categoria": bundle.categoria,
        "categoria_nome": bundle.get_categoria_display(),
        "descricao": bundle.descricao,
        "recompensa": bundle.recompensa,
        "imagem_url": url_da_imagem("bundles", bundle.imagem),
        "total_itens": total,
        "meta": meta,
        "entregues": entregues,
        "coletados": coletados,
        "concluidos": concluidos,
        "progresso": round(concluidos * 100 / meta) if meta else 0,
        "completo": meta > 0 and entregues >= meta,
    }


def percentual(parte, todo):
    return round(parte * 100 / todo) if todo else 0


def pacotes(request):
    if request.method != "GET":
        return JsonResponse({"erro": "Método não permitido."}, status=405)

    categorias = []
    soma_meta = soma_concluidos = pacotes_completos = total_pacotes = 0

    for codigo, nome in Bundle.CATEGORIAS:
        lista = []
        for bundle in Bundle.objects.filter(categoria=codigo).prefetch_related("itens"):
            lista.append(progresso_do_pacote(bundle))

        meta = sum(p["meta"] for p in lista)
        concluidos = sum(p["concluidos"] for p in lista)
        completos = sum(1 for p in lista if p["completo"])

        categorias.append({
            "codigo": codigo,
            "nome": nome,
            "pacotes": lista,
            "pacotes_completos": completos,
            "total_pacotes": len(lista),
            "progresso": percentual(concluidos, meta),
            "completa": len(lista) > 0 and completos == len(lista),
        })

        soma_meta += meta
        soma_concluidos += concluidos
        pacotes_completos += completos
        total_pacotes += len(lista)

    resumo = {
        "progresso_geral": percentual(soma_concluidos, soma_meta),
        "pacotes_completos": pacotes_completos,
        "total_pacotes": total_pacotes,
        "total_itens": Item.objects.count(),
        "itens_entregues": Item.objects.filter(entregue=True).count(),
        "itens_coletados": Item.objects.filter(coletado=True).count(),
        "itens_pendentes": Item.objects.filter(entregue=False).count(),
    }
    return JsonResponse({"resumo": resumo, "categorias": categorias})


# ---------------------------------------------------------------------------
# Página que consome a API
# ---------------------------------------------------------------------------

def pagina(request):
    return render(request, "tracker/index.html", {"estacoes": ESTACOES[:-1]})
