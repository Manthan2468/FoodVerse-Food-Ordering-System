"""Django admin configuration for customer reviews, photos, and likes."""

from django.contrib import admin

from .models import Review, ReviewImage, ReviewLike


class ReviewImageInline(admin.TabularInline):
    model = ReviewImage
    extra = 0
    readonly_fields = ("uploaded_at",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "restaurant", "order", "rating", "is_edited", "is_active", "created_at")
    list_filter = ("rating", "is_active", "is_edited", "created_at")
    search_fields = ("user__username", "restaurant__name", "review_message")
    list_editable = ("is_active",)
    readonly_fields = ("created_at", "updated_at")
    inlines = (ReviewImageInline,)
    ordering = ("-created_at",)
    actions = ("activate_reviews", "hide_reviews")

    @admin.action(description="Show selected reviews")
    def activate_reviews(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description="Hide selected reviews")
    def hide_reviews(self, request, queryset):
        queryset.update(is_active=False)


@admin.register(ReviewImage)
class ReviewImageAdmin(admin.ModelAdmin):
    list_display = ("id", "review", "image", "uploaded_at")
    search_fields = ("review__user__username", "review__restaurant__name")
    readonly_fields = ("uploaded_at",)


@admin.register(ReviewLike)
class ReviewLikeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "review", "liked_at")
    search_fields = ("user__username", "review__restaurant__name")
    readonly_fields = ("liked_at",)
