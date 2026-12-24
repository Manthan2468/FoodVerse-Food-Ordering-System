"""Django admin configuration for carts, delivery addresses, and orders."""

from django.contrib import admin

from .models import Cart, CartItem, DeliveryAddress, Order, OrderItem


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ("added_at",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "quantity", "price")


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "item_count", "created_at")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("created_at",)
    inlines = (CartItemInline,)
    ordering = ("-created_at",)

    @admin.display(description="Items")
    def item_count(self, obj: Cart) -> int:
        return obj.items.count()


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("id", "cart", "product", "quantity", "line_total", "added_at")
    list_filter = ("added_at",)
    search_fields = ("cart__user__username", "product__name")
    readonly_fields = ("added_at",)

    @admin.display(description="Total (₹)")
    def line_total(self, obj: CartItem):
        return obj.total_price()


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "phone", "city", "state", "pincode", "is_default")
    list_filter = ("city", "state", "is_default")
    search_fields = ("full_name", "user__username", "phone", "city", "pincode")
    list_editable = ("is_default",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "restaurant",
        "total_amount",
        "payment_method",
        "is_paid",
        "order_status",
        "is_cancelled",
        "order_date",
    )
    list_filter = ("order_status", "payment_method", "is_paid", "is_cancelled", "order_date")
    search_fields = ("id", "user__username", "user__email", "restaurant__name")
    list_editable = ("order_status",)
    readonly_fields = ("order_date",)
    inlines = (OrderItemInline,)
    ordering = ("-order_date",)
    actions = ("mark_preparing", "mark_out_for_delivery", "mark_delivered")

    @admin.action(description="Mark selected orders as Preparing")
    def mark_preparing(self, request, queryset):
        queryset.filter(is_cancelled=False).update(order_status="Preparing")

    @admin.action(description="Mark selected orders as Out for Delivery")
    def mark_out_for_delivery(self, request, queryset):
        queryset.filter(is_cancelled=False).update(order_status="Out for Delivery")

    @admin.action(description="Mark selected orders as Delivered")
    def mark_delivered(self, request, queryset):
        queryset.filter(is_cancelled=False).update(order_status="Delivered")


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "product", "quantity", "price", "item_subtotal")
    search_fields = ("order__id", "product__name")

    @admin.display(description="Subtotal (₹)")
    def item_subtotal(self, obj: OrderItem):
        return obj.subtotal()
