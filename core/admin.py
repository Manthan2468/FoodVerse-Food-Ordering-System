from django.contrib import admin
from .models import FAQ, DeliveryZone


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'category', 'order', 'is_active', 'updated_at')
    list_filter = ('category', 'is_active')
    search_fields = ('question', 'answer')
    list_editable = ('order', 'is_active')
    ordering = ('order', 'id')


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(admin.ModelAdmin):
    list_display = ('area_name', 'city', 'pincode', 'estimated_time', 'delivery_fee', 'is_active')
    list_filter = ('city', 'is_active')
    search_fields = ('area_name', 'city', 'pincode')
    list_editable = ('estimated_time', 'delivery_fee', 'is_active')
    ordering = ('city', 'area_name')
