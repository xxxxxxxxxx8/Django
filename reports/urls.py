from django.urls import path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('new/', views.write, name='new'),
    path('<int:pk>/', views.detail, name='report'),
    path('<int:pk>/edit/', views.write, name='edit'),
    path('<int:pk>/move/', views.move, name='move'),
    path('<int:pk>/delete/', views.delete, name='delete'),
    path('<int:pk>/export/', views.export, name='export'),
]
