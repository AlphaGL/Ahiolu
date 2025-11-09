from django.urls import path
from . import views

app_name = 'chatbot'

urlpatterns = [
    path('', views.chatbot_page, name='chat_page'),
    path('api/chat/', views.chat_api, name='chat_api'),
    path('api/history/', views.get_chat_history, name='chat_history'),
    path('api/clear/', views.clear_chat_history, name='clear_history'),
]