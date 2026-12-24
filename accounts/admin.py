"""Django admin configuration for FoodVerse customer profiles."""

from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone_number", "user_email", "is_active_user", "date")
    search_fields = ("user__username", "user__email", "phone_number")
    list_filter = ("user__is_active", "date")
    readonly_fields = ("date",)
    ordering = ("-date",)

    @admin.display(description="Email", ordering="user__email")
    def user_email(self, obj: Profile) -> str:
        return obj.user.email

    @admin.display(description="Verified", boolean=True, ordering="user__is_active")
    def is_active_user(self, obj: Profile) -> bool:
        return obj.user.is_active
