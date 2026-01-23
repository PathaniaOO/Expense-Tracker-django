import os
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone

from expenses.models import Category, Account, Income, Expense, Transfer


class Command(BaseCommand):
    help = "Seed demo data (safe + idempotent)."
    
    def handle(self, *args, **kwargs):
        raw = os.getenv("ALLOW_SEED", "false")
        val = (raw or "").strip().lower()

        # ✅ Safety switch (whitespace safe)
        if val != "true":
            self.stdout.write(f"ALLOW_SEED raw repr = {repr(raw)}")
            self.stdout.write(self.style.WARNING(
                "❌ Seeding disabled. Set ALLOW_SEED=true to run."
            ))
        return


        User = get_user_model()

        demo_username = os.getenv("DEMO_USERNAME", "demo")
        demo_password = os.getenv("DEMO_PASSWORD", "demo@123")

        # ✅ Create demo user
        user, created = User.objects.get_or_create(username=demo_username)
        if created:
            user.set_password(demo_password)
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"✅ Created demo user: {demo_username}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"✅ Demo user exists: {demo_username}"))

        # ✅ Categories (unique per user by constraint)
        category_names = [
            "Food", "Travel", "Bills", "Shopping", "Entertainment", "Health", "Salary", "Other"
        ]
        categories = {}
        for name in category_names:
            cat, _ = Category.objects.get_or_create(user=user, name=name)
            categories[name] = cat

        # ✅ Accounts
        cash, _ = Account.objects.get_or_create(
            user=user, name="Cash", defaults={"balance": Decimal("0.00")}
        )
        bank, _ = Account.objects.get_or_create(
            user=user, name="Bank", defaults={"balance": Decimal("0.00")}
        )

        # ✅ Seed incomes (idempotent using description as unique-ish marker)
        incomes_data = [
            ("January Salary", Decimal("30000.00"), bank),
            ("Freelance Payment", Decimal("8000.00"), bank),
            ("Cash Gift", Decimal("1500.00"), cash),
        ]

        for desc, amt, acc in incomes_data:
            Income.objects.get_or_create(
                user=user,
                account=acc,
                description=desc,
                defaults={"amount": amt},
            )

        # ✅ Seed expenses (idempotent using description)
        expenses_data = [
            ("Groceries - Big Basket", Decimal("950.00"), cash, categories["Food"]),
            ("Restaurant - Dinner", Decimal("620.00"), cash, categories["Food"]),
            ("Electricity Bill", Decimal("1200.00"), bank, categories["Bills"]),
            ("Internet Recharge", Decimal("799.00"), bank, categories["Bills"]),
            ("Movie Tickets", Decimal("450.00"), cash, categories["Entertainment"]),
            ("Gym Membership", Decimal("999.00"), bank, categories["Health"]),
            ("Shopping - Clothes", Decimal("1499.00"), bank, categories["Shopping"]),
            ("Uber Ride", Decimal("220.00"), cash, categories["Travel"]),
        ]

        for desc, amt, acc, cat in expenses_data:
            Expense.objects.get_or_create(
                user=user,
                account=acc,
                category=cat,
                description=desc,
                defaults={"amount": amt},
            )

        # ✅ Seed one transfer (idempotent)
        # Transfer has no unique constraint, so we use a safe check:
        exists = Transfer.objects.filter(
            user=user,
            from_account=bank,
            to_account=cash,
            amount=Decimal("2000.00"),
        ).exists()

        if not exists:
            Transfer.objects.create(
                user=user,
                from_account=bank,
                to_account=cash,
                amount=Decimal("2000.00"),
            )

        # ✅ Print balances after seeding
        cash.refresh_from_db()
        bank.refresh_from_db()

        self.stdout.write(self.style.SUCCESS("✅ Demo data seeded successfully."))
        self.stdout.write(self.style.SUCCESS(f"Cash balance: {cash.balance}"))
        self.stdout.write(self.style.SUCCESS(f"Bank balance: {bank.balance}"))
