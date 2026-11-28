import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from tracker.models import Bundle, Item

ARQUIVO = Path(__file__).resolve().parents[2] / "data" / "centro_comunitario.json"


class Command(BaseCommand):
    help = "Cadastra os pacotes e itens do Centro Comunitário (pode rodar mais de uma vez)."

    @transaction.atomic
    def handle(self, *args, **options):
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)

        pacotes_novos = itens_novos = 0

        for pacote in dados["pacotes"]:
            # update_or_create: não duplica o pacote se o comando rodar de novo
            bundle, criado = Bundle.objects.update_or_create(
                nome=pacote["nome"],
                defaults={
                    "categoria": pacote["categoria"],
                    "descricao": pacote["descricao"],
                    "recompensa": pacote["recompensa"],
                    "imagem": pacote["imagem"],
                    "ordem": pacote["ordem"],
                    "itens_necessarios": pacote["itens_necessarios"],
                },
            )
            pacotes_novos += criado

            # Um pacote pode pedir o mesmo item duas vezes (ex.: Wood x99 duas vezes).
            # Por isso contamos quantas vezes cada item aparece e só criamos o que falta.
            # Itens já existentes não são alterados, então o progresso do jogador é mantido.
            chave = lambda i: (i["nome"], i["quantidade"], i["qualidade"])
            esperado = Counter(chave(i) for i in pacote["itens"])
            for item in pacote["itens"]:
                nome, quantidade, qualidade = chave(item)
                existentes = Item.objects.filter(
                    bundle=bundle, nome=nome,
                    quantidade_necessaria=quantidade, qualidade=qualidade,
                ).count()
                if existentes >= esperado[chave(item)]:
                    continue
                Item.objects.create(
                    bundle=bundle,
                    nome=nome,
                    quantidade_necessaria=quantidade,
                    qualidade=qualidade,
                    estacao=item["estacao"],
                    localizacao=item["localizacao"],
                    imagem=item["imagem"],
                )
                itens_novos += 1

        self.stdout.write(self.style.SUCCESS(
            f"Carga concluída: {pacotes_novos} pacotes novos, {itens_novos} itens novos. "
            f"Total no banco: {Bundle.objects.count()} pacotes e {Item.objects.count()} itens."
        ))
