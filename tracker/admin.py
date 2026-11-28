from django.contrib import admin

from .models import Bundle, Item


class ItemInline(admin.TabularInline):
    model = Item
    extra = 0
    fields = ["nome", "quantidade_necessaria", "qualidade", "estacao", "coletado", "entregue"]


@admin.register(Bundle)
class BundleAdmin(admin.ModelAdmin):
    list_display = ["nome", "categoria", "itens_necessarios", "recompensa", "ordem"]
    list_filter = ["categoria"]
    search_fields = ["nome"]
    inlines = [ItemInline]


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = [
        "nome", "bundle", "quantidade_necessaria", "qualidade",
        "estacao", "coletado", "entregue",
    ]
    list_filter = ["bundle__categoria", "coletado", "entregue", "qualidade"]
    list_editable = ["coletado", "entregue"]
    search_fields = ["nome", "localizacao"]
