from django.urls import path

from . import views

urlpatterns = [
    path("", views.pagina),
    path("api/itens/", views.itens),
    path("api/itens/<int:id>/", views.item_detalhe),
    path("api/pacotes/", views.pacotes),
]
