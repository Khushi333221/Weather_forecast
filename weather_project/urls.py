from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView
from weather import views  # replace with your actual app name

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='index'),  # Your homepage view
    path('sales/', RedirectView.as_view(url='/', permanent=False)),  # Redirect old sales path
]
