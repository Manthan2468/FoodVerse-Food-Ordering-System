"""Django admin configuration for categories, restaurants, and menu products."""

from django.contrib import admin

from .models import Category, Product, Restaurant


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "product_count", "created_at")
    search_fields = ("name",)
    readonly_fields = ("created_at",)
    ordering = ("id",)

    @admin.display(description="Products")
    def product_count(self, obj: Category) -> int:
        return obj.product_set.count()


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "location", "rating", "time_to_deliver", "opening_hours", "closed_hours")
    list_filter = ("location",)
    search_fields = ("name", "location", "restaurant_description")
    ordering = ("-rating", "name")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "restaurant", "price", "rating", "is_available", "is_popular")
    list_filter = ("category", "restaurant", "is_available", "is_popular")
    search_fields = ("name", "description", "restaurant__name", "category__name")
    list_editable = ("price", "is_available", "is_popular")
    readonly_fields = ("created_at",)
    ordering = ("-rating", "name")
    actions = ("mark_available", "mark_unavailable", "mark_popular")

    @admin.action(description="Mark selected products as available")
    def mark_available(self, request, queryset):
        queryset.update(is_available=True)

    @admin.action(description="Mark selected products as unavailable")
    def mark_unavailable(self, request, queryset):
        queryset.update(is_available=False)

    @admin.action(description="Mark selected products as popular")
    def mark_popular(self, request, queryset):
        queryset.update(is_popular=True)
