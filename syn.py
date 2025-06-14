import os
import django
from django.db import IntegrityError

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "master.settings")  # Change if your settings module is different
django.setup()

from django.contrib.auth import get_user_model
from main.models import (
    LocationCategory, Products, Services,
    ProductRating, ServiceRating
)

User = get_user_model()

def sync_users(db1, db2):
    print("👥 Syncing Custom Users...")
    for user in User.objects.using(db1).all():
        try:
            User.objects.using(db2).update_or_create(
                id=user.id,
                defaults={
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'phone': user.phone,
                    'profile': user.profile,
                    'is_active': user.is_active,
                    'is_staff': user.is_staff,
                    'is_superuser': user.is_superuser,
                    'last_login': user.last_login,
                    'date_joined': user.date_joined,
                }
            )
            print(f"✅ Synced: {user.email}")
        except Exception as e:
            print(f"❌ Error syncing user {user.email}: {e}")
    print("✅ Finished syncing Custom Users.\n")


def sync_location_categories(db1, db2):
    print("📦 Syncing Location Categories...")
    for cat in LocationCategory.objects.using(db1).all():
        try:
            LocationCategory.objects.using(db2).update_or_create(
                id=cat.id,
                defaults={
                    'category': cat.category,
                    'country': cat.country,
                    'state': cat.state,
                    'city': cat.city,
                    'status': cat.status,
                }
            )
            print(f"✅ Category: {cat}")
        except Exception as e:
            print(f"❌ Error syncing category ID {cat.id}: {e}")
    print("✅ Finished syncing Location Categories.\n")


def sync_products(db1, db2):
    print("🛒 Syncing Products...")
    db2_ids = set(Products.objects.using(db2).values_list('id', flat=True))
    products = Products.objects.using(db1).exclude(id__in=db2_ids)

    for product in products:
        try:
            user = User.objects.using(db2).get(id=product.user.id)
            Products.objects.using(db2).create(
                id=product.id,
                user=user,
                product_name=product.product_name,
                product_image=product.product_image,
                product_description=product.product_description,
                product_price=product.product_price,
                product_category=product.product_category,
                product_country=product.product_country,
                product_state=product.product_state,
                product_city=product.product_city,
                product_status=product.product_status,
                product_brand=product.product_brand,
                product_provider_phone=product.product_provider_phone,
                is_paid=product.is_paid,
                is_promoted=product.is_promoted,
                promotion_fee=product.promotion_fee,
            )
            print(f"✅ Product synced: {product.product_name}")
        except Exception as e:
            print(f"❌ Error syncing product {product.product_name}: {e}")
    print("✅ Finished syncing Products.\n")


def sync_services(db1, db2):
    print("🛠️ Syncing Services...")
    db2_ids = set(Services.objects.using(db2).values_list('id', flat=True))
    services = Services.objects.using(db1).exclude(id__in=db2_ids)

    for service in services:
        try:
            user = User.objects.using(db2).get(id=service.user.id)
            Services.objects.using(db2).create(
                id=service.id,
                user=user,
                service_name=service.service_name,
                service_image=service.service_image,
                service_description=service.service_description,
                service_category=service.service_category,
                service_country=service.service_country,
                service_state=service.service_state,
                service_city=service.service_city,
                service_provider_name=service.service_provider_name,
                service_provider_expertise=service.service_provider_expertise,
                service_provider_experience_year=service.service_provider_experience_year,
                service_provider_email=service.service_provider_email,
                service_provider_phone=service.service_provider_phone,
                service_status=service.service_status,
                other_service_a=service.other_service_a,
                other_service_b=service.other_service_b,
                other_service_c=service.other_service_c,
                is_paid=service.is_paid,
                is_promoted=service.is_promoted,
                promotion_fee=service.promotion_fee,
            )
            print(f"✅ Service synced: {service.service_name}")
        except Exception as e:
            print(f"❌ Error syncing service {service.service_name}: {e}")
    print("✅ Finished syncing Services.\n")


def sync_ratings(db1, db2):
    print("⭐ Syncing Product Ratings...")
    for rating in ProductRating.objects.using(db1).all():
        try:
            user = User.objects.using(db2).get(id=rating.user.id)
            product = Products.objects.using(db2).get(id=rating.product.id)
            ProductRating.objects.using(db2).update_or_create(
                id=rating.id,
                defaults={
                    'user': user,
                    'product': product,
                    'user_name': rating.user_name,
                    'rating': rating.rating,
                    'review': rating.review,
                    'created_at': rating.created_at,
                }
            )
            print(f"✅ Product Rating by {user.email} for {product.product_name}")
        except Exception as e:
            print(f"❌ Error syncing product rating ID {rating.id}: {e}")

    print("⭐ Syncing Service Ratings...")
    for rating in ServiceRating.objects.using(db1).all():
        try:
            user = User.objects.using(db2).get(id=rating.user.id)
            service = Services.objects.using(db2).get(id=rating.service.id)
            ServiceRating.objects.using(db2).update_or_create(
                id=rating.id,
                defaults={
                    'user': user,
                    'service': service,
                    'user_name': rating.user_name,
                    'rating': rating.rating,
                    'review': rating.review,
                    'created_at': rating.created_at,
                }
            )
            print(f"✅ Service Rating by {user.email} for {service.service_name}")
        except Exception as e:
            print(f"❌ Error syncing service rating ID {rating.id}: {e}")

    print("✅ Finished syncing Ratings.\n")


def sync_all():
    db1 = 'default'
    db2 = 'db2'

    sync_users(db1, db2)
    sync_location_categories(db1, db2)
    sync_products(db1, db2)
    sync_services(db1, db2)
    sync_ratings(db1, db2)

    print("\n🎉 Done syncing everything from default → db2!")

if __name__ == "__main__":
    sync_all()
