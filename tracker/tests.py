import json
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from .models import Bundle, Item


class ApiItensTests(TestCase):
    def setUp(self):
        self.bundle = Bundle.objects.create(nome="Spring Crops Bundle", categoria="pantry", ordem=1)
        self.outro = Bundle.objects.create(
            nome="Animal Bundle", categoria="pantry", ordem=2, itens_necessarios=1
        )
        self.parsnip = Item.objects.create(
            nome="Parsnip", bundle=self.bundle, estacao="Primavera", quantidade_necessaria=1
        )
        self.potato = Item.objects.create(
            nome="Potato", bundle=self.bundle, estacao="Primavera", coletado=True
        )
        self.leite = Item.objects.create(nome="Large Milk", bundle=self.outro, estacao="Todas")

    def enviar(self, metodo, url, dados):
        corpo = dados if isinstance(dados, str) else json.dumps(dados)
        return getattr(self.client, metodo)(url, corpo, content_type="application/json")

    # GET lista ---------------------------------------------------------------
    def test_get_lista(self):
        resposta = self.client.get("/api/itens/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/json")
        self.assertEqual(len(resposta.json()["itens"]), 3)

    def test_filtros(self):
        self.assertEqual(self.client.get("/api/itens/?status=coletados").json()["total"], 1)
        self.assertEqual(self.client.get("/api/itens/?status=pendentes").json()["total"], 3)
        self.assertEqual(self.client.get("/api/itens/?busca=pars").json()["total"], 1)
        # "Todas" também aparece no filtro de uma estação específica
        self.assertEqual(self.client.get("/api/itens/?estacao=Inverno").json()["total"], 1)
        self.assertEqual(self.client.get("/api/itens/?categoria=vault").json()["total"], 0)
        self.assertEqual(self.client.get("/api/itens/?status=xyz").status_code, 400)

    # GET por id --------------------------------------------------------------
    def test_get_por_id(self):
        resposta = self.client.get(f"/api/itens/{self.parsnip.id}/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["nome"], "Parsnip")

    def test_get_inexistente_404(self):
        resposta = self.client.get("/api/itens/9999/")
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta.json(), {"erro": "Item não encontrado."})

    # POST --------------------------------------------------------------------
    def test_post_cria(self):
        resposta = self.enviar("post", "/api/itens/", {
            "nome": "Cauliflower", "bundle": self.bundle.id, "quantidade_necessaria": 1,
            "estacao": "Primavera",
        })
        self.assertEqual(resposta.status_code, 201)
        self.assertTrue(Item.objects.filter(nome="Cauliflower").exists())
        self.assertFalse(resposta.json()["coletado"])
        self.assertFalse(resposta.json()["entregue"])

    def test_post_sem_campo_obrigatorio_400(self):
        for campo in ["nome", "bundle", "quantidade_necessaria"]:
            dados = {"nome": "X", "bundle": self.bundle.id, "quantidade_necessaria": 1}
            dados.pop(campo)
            resposta = self.enviar("post", "/api/itens/", dados)
            self.assertEqual(resposta.status_code, 400)
            self.assertEqual(resposta.json()["erro"], f"O campo {campo} é obrigatório.")
        self.assertEqual(self.enviar("post", "/api/itens/", {"nome": "", "bundle": 1}).status_code, 400)
        self.assertEqual(Item.objects.count(), 3)

    def test_post_dados_invalidos_400(self):
        base = {"nome": "X", "bundle": self.bundle.id, "quantidade_necessaria": 1}
        invalidos = [
            {"quantidade_necessaria": "abc"},
            {"quantidade_necessaria": 0},
            {"quantidade_necessaria": True},
            {"bundle": 9999},
            {"estacao": "Chuva"},
            {"qualidade": "iridio"},
            {"coletado": "sim"},
        ]
        for alteracao in invalidos:
            resposta = self.enviar("post", "/api/itens/", {**base, **alteracao})
            self.assertEqual(resposta.status_code, 400, alteracao)
            self.assertIn("erro", resposta.json())
        self.assertEqual(self.enviar("post", "/api/itens/", "{nao e json").status_code, 400)
        self.assertEqual(self.enviar("post", "/api/itens/", "[1, 2]").status_code, 400)
        self.assertEqual(Item.objects.count(), 3)

    # PUT ---------------------------------------------------------------------
    def test_put_altera(self):
        resposta = self.enviar("put", f"/api/itens/{self.parsnip.id}/", {
            "quantidade_necessaria": 5, "qualidade": "ouro",
        })
        self.assertEqual(resposta.status_code, 200)
        self.parsnip.refresh_from_db()
        self.assertEqual(self.parsnip.quantidade_necessaria, 5)
        self.assertEqual(self.parsnip.qualidade, "ouro")
        self.assertEqual(self.parsnip.nome, "Parsnip")  # não enviado = mantém

    def test_coletado_e_entregue_independentes(self):
        url = f"/api/itens/{self.parsnip.id}/"
        self.enviar("put", url, {"coletado": True})
        self.parsnip.refresh_from_db()
        self.assertTrue(self.parsnip.coletado)
        self.assertFalse(self.parsnip.entregue)

        self.enviar("put", url, {"entregue": True})
        self.enviar("put", url, {"coletado": False})
        self.parsnip.refresh_from_db()
        self.assertFalse(self.parsnip.coletado)
        self.assertTrue(self.parsnip.entregue)

    def test_put_inexistente_404(self):
        resposta = self.enviar("put", "/api/itens/9999/", {"entregue": True})
        self.assertEqual(resposta.status_code, 404)
        self.assertIn("erro", resposta.json())

    def test_put_invalido_400(self):
        url = f"/api/itens/{self.parsnip.id}/"
        self.assertEqual(self.enviar("put", url, {"nome": ""}).status_code, 400)
        self.assertEqual(self.enviar("put", url, {"entregue": "talvez"}).status_code, 400)
        self.assertEqual(self.enviar("put", url, {}).status_code, 400)
        self.assertEqual(self.enviar("put", url, "{ruim").status_code, 400)
        self.parsnip.refresh_from_db()
        self.assertEqual(self.parsnip.nome, "Parsnip")

    # DELETE ------------------------------------------------------------------
    def test_delete_204_sem_conteudo(self):
        resposta = self.client.delete(f"/api/itens/{self.parsnip.id}/")
        self.assertEqual(resposta.status_code, 204)
        self.assertEqual(resposta.content, b"")
        self.assertFalse(Item.objects.filter(id=self.parsnip.id).exists())
        # Excluir de novo: 404
        self.assertEqual(self.client.delete(f"/api/itens/{self.parsnip.id}/").status_code, 404)

    # 405 ---------------------------------------------------------------------
    def test_metodo_nao_permitido_405(self):
        self.assertEqual(self.client.delete("/api/itens/").status_code, 405)
        self.assertEqual(self.client.patch(f"/api/itens/{self.parsnip.id}/").status_code, 405)
        self.assertEqual(self.client.post("/api/pacotes/").status_code, 405)

    # Progresso ---------------------------------------------------------------
    def test_progresso_conta_so_entregues(self):
        dados = self.client.get("/api/pacotes/").json()
        self.assertEqual(dados["resumo"]["progresso_geral"], 0)
        self.assertEqual(dados["resumo"]["itens_coletados"], 1)

        # Coletar não conta como concluído
        self.enviar("put", f"/api/itens/{self.parsnip.id}/", {"coletado": True})
        self.assertEqual(self.client.get("/api/pacotes/").json()["resumo"]["progresso_geral"], 0)

        # Spring Crops: 1 de 2 entregues. Animal (meta 1): 1 de 1 → completo.
        self.enviar("put", f"/api/itens/{self.parsnip.id}/", {"entregue": True})
        self.enviar("put", f"/api/itens/{self.leite.id}/", {"entregue": True})
        dados = self.client.get("/api/pacotes/").json()
        pantry = next(c for c in dados["categorias"] if c["codigo"] == "pantry")
        spring, animal = pantry["pacotes"]
        self.assertEqual(spring["progresso"], 50)
        self.assertFalse(spring["completo"])
        self.assertTrue(animal["completo"])
        self.assertEqual(pantry["progresso"], round(2 * 100 / 3))
        self.assertEqual(dados["resumo"]["pacotes_completos"], 1)
        self.assertEqual(dados["resumo"]["itens_pendentes"], 1)


class PaginaTests(TestCase):
    def test_pagina_inicial(self):
        resposta = self.client.get("/")
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "tracker/js/app.js")


class CargaInicialTests(TestCase):
    def test_carga_sem_duplicar(self):
        call_command("carregar_dados", stdout=StringIO())
        self.assertEqual(Bundle.objects.count(), 30)
        total = Item.objects.count()
        self.assertGreaterEqual(total, 3)
        self.assertEqual(Item.objects.filter(bundle__nome="Construction Bundle", nome="Wood").count(), 2)

        # Marca progresso e roda de novo: não duplica e não apaga o progresso
        item = Item.objects.first()
        item.entregue = True
        item.save()
        call_command("carregar_dados", stdout=StringIO())
        self.assertEqual(Item.objects.count(), total)
        item.refresh_from_db()
        self.assertTrue(item.entregue)

        for categoria, _ in Bundle.CATEGORIAS:
            self.assertTrue(Bundle.objects.filter(categoria=categoria).exists())
