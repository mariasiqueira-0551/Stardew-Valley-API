from django.db import models


class Bundle(models.Model):
    """Um pacote do Centro Comunitário (ex.: Pacote de Colheitas de Primavera)."""

    CATEGORIAS = [
        ("crafts_room", "Sala de Artesanato"),
        ("pantry", "Despensa"),
        ("fish_tank", "Aquário"),
        ("boiler_room", "Sala da Caldeira"),
        ("bulletin_board", "Quadro de Avisos"),
        ("vault", "Cofre"),
    ]

    nome = models.CharField(max_length=100, unique=True)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS)
    descricao = models.TextField("descrição", blank=True)
    recompensa = models.CharField(max_length=100, blank=True)
    imagem = models.CharField(max_length=100, blank=True)
    ordem = models.PositiveSmallIntegerField(default=0)
    # Alguns pacotes pedem só parte dos itens (ex.: 5 de 6).
    # Vazio significa que todos os itens do pacote são necessários.
    itens_necessarios = models.PositiveSmallIntegerField("itens necessários", null=True, blank=True)

    class Meta:
        ordering = ["ordem", "nome"]
        verbose_name = "pacote"
        verbose_name_plural = "pacotes"

    def __str__(self):
        return self.nome


class Item(models.Model):
    """Um item que precisa ser entregue em um pacote."""

    QUALIDADES = [
        ("normal", "Normal"),
        ("prata", "Prata"),
        ("ouro", "Ouro"),
    ]

    nome = models.CharField(max_length=100)
    imagem = models.CharField(max_length=100, blank=True)
    estacao = models.CharField("estação", max_length=60, default="Todas")
    localizacao = models.CharField("localização", max_length=200, blank=True)
    bundle = models.ForeignKey(
        Bundle, on_delete=models.CASCADE, related_name="itens", verbose_name="pacote"
    )
    quantidade_necessaria = models.PositiveIntegerField("quantidade necessária", default=1)
    qualidade = models.CharField(max_length=10, choices=QUALIDADES, default="normal")
    coletado = models.BooleanField(default=False)
    entregue = models.BooleanField(default=False)

    class Meta:
        ordering = ["bundle__ordem", "id"]
        verbose_name = "item"
        verbose_name_plural = "itens"

    def __str__(self):
        return f"{self.nome} ({self.bundle.nome})"
