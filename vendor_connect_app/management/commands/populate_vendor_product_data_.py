from django.core.management.base import BaseCommand
from django.conf import settings
import csv
import os
import datetime
from vendor_connect_app.models import Vendor, Product, VendorProduct


class Command(BaseCommand):
    help = "Script to populate vendors and their products from scratch."

    def handle(self, *args, **kwargs):
        # Your script logic here
        # Paths to your CSV files
        vendors_csv_path = os.path.join(
            settings.BASE_DIR, "vendor_connect_app", "data", "vendor.csv"
        )
        products_csv_path = os.path.join(
            settings.BASE_DIR, "vendor_connect_app", "data", "product.csv"
        )
        vendor_stock_csv_path = os.path.join(
            settings.BASE_DIR, "vendor_connect_app", "data", "vendor_product.csv"
        )
        # Clear the tables
        Vendor.objects.all().delete()
        Product.objects.all().delete()
        VendorProduct.objects.all().delete()

        # Function to generate a product code (if needed)
        def generate_product_code(code):
            # Implement your logic for generating product codes
            return code + "-" + str(Product.objects.count() + 1).zfill(4)

        def generate_vendor_code():
            return "V" + str(Vendor.objects.count() + 1).zfill(4)

        # Load vendors from CSV and save to database
        with open(vendors_csv_path, newline="") as vendors_csv:
            vendors_reader = csv.DictReader(vendors_csv)
            for row in vendors_reader:
                Vendor.objects.get_or_create(
                    # id=row["id"],  # Assuming 'id' is provided in the CSV
                    code=row["code"],
                    name=row["name"],
                    email=row["email"],
                    phone=row["phone"],
                    address=row["address"],
                    defaults={
                        "code": generate_vendor_code(),
                        "stock_visible": row.get("stock_visible", "1") == "1",
                        # You may need to handle ForeignKey fields for 'geographical_zone' and 'geographical_level'
                    },
                )

        # Load products from CSV and save to database
        with open(products_csv_path, newline="") as products_csv:
            products_reader = csv.DictReader(products_csv)
            for row in products_reader:
                Product.objects.get_or_create(
                    name=row["name"],
                    code=generate_product_code(row["code"]),
                    defaults={
                        # "code": generate_product_code(code),  # Generate a code if not provided
                        "description": row.get("description", ""),
                        # Add other fields if they exist in the CSV
                    },
                )

        # Load vendor stock data from CSV and save to database
        vendor_products = []
        with open(vendor_stock_csv_path, newline="") as vendor_stock_csv:
            stock_reader = csv.DictReader(vendor_stock_csv)
            for row in stock_reader:
                try:
                    vendor = Vendor.objects.get(code=row["vendor_id"])
                    # product = Product.objects.get(name=row["name"])
                    products = Product.objects.filter(name=row["name"])
                    if products.exists():
                        # Choose the first product if multiple products exist with the same name
                        product = products.first()
                    else:
                        print(f"Product with name {row['name']} does not exist.")
                        continue

                    # Round the quantity and convert to integer
                    quantity = round(float(row["quantity"]))
                    if quantity < 0:
                        print(
                            f"Quantity {quantity} for product {row['name']} is negative. Skipping this entry."
                        )
                        continue

                    vendor_product = VendorProduct(
                        vendor=vendor,
                        product=product,
                        stock_date=row["stock_date"],
                        quantity=quantity,
                    )
                    vendor_products.append(vendor_product)

                except Vendor.DoesNotExist:
                    print(f"Vendor with id {row['vendor_id']} does not exist.")
                # except Product.DoesNotExist:
                #     print(f"Product with name {row['name']} does not exist.")

        # Bulk create VendorProduct entries for efficiency
        VendorProduct.objects.bulk_create(vendor_products)

        print("Data imported successfully.")

        self.stdout.write(self.style.SUCCESS("Successfully ran the script"))
