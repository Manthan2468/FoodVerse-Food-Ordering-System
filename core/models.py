from django.db import models


class FAQ(models.Model):
    CATEGORY_CHOICES = (
        ('Orders', 'Orders'),
        ('Delivery', 'Delivery'),
        ('Payments', 'Payments'),
        ('Account', 'Account'),
        ('Reviews', 'Reviews'),
        ('General', 'General'),
    )

    question = models.CharField(max_length=255)
    answer = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='General')
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'FAQ'
        verbose_name_plural = 'FAQs'
        ordering = ('order', 'id')

    def __str__(self):
        return f"[{self.category}] {self.question}"


class DeliveryZone(models.Model):
    area_name = models.CharField(max_length=120)
    city = models.CharField(max_length=80, default='Surat')
    pincode = models.CharField(max_length=10, db_index=True)
    estimated_time = models.CharField(max_length=40, default='25-35 min')
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=2, default=50)
    free_delivery_above = models.DecimalField(max_digits=8, decimal_places=2, default=200)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Delivery Zone'
        verbose_name_plural = 'Delivery Zones'
        ordering = ('city', 'area_name')

    def __str__(self):
        return f"{self.area_name}, {self.city} ({self.pincode})"
