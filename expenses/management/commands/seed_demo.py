import os
import random
from decimal import Decimal
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone

from expenses.models import Category, Account, Expense, Income, Transfer


class Command(BaseCommand):
    help = "Seed demo data (production-safe + idempotent)."

    def handle(self, *args, **kwargs):
        # ✅ Safety switch (must be enabled explicitly)
        raw = os.getenv("ALLOW_SEED", "false")
        val = (raw or "").strip().lower()

        if val != "true":
            self.stdout.write(self.style.WARNING(
                f"❌ Seeding disabled. ALLOW_SEED={repr(raw)} (set ALLOW_SEED=true to run)"
            ))
            return

        User = get_user_model()

        demo_username = os.getenv("DEMO_USERNAME", "demo")
        demo_password = os.getenv("DEMO_PASSWORD", "demo@123")

        # ✅ Create/get demo user
        user, created = User.objects.get_or_create(username=demo_username)
        if created:
            user.set_password(demo_password)
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"✅ Created demo user: {demo_username}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"✅ Demo user exists: {demo_username}"))

        # ----------------------------
        # 1) Categories (unique per user)
        # ----------------------------
        category_names = [
            "Food", "Travel", "Rent", "Shopping", "Utilities", "Entertainment", "Health", "Other"
        ]

        categories = {}
        for name in category_names:
            cat, _ = Category.objects.get_or_create(user=user, name=name)
            categories[name] = cat

        # ----------------------------
        # 2) Accounts (unique per user)
        # Start with 0 so your model logic builds balance correctly.
        # ----------------------------
        acc1, _ = Account.objects.get_or_create(
            user=user,
            name="SBI Savings",
            defaults={"balance": Decimal("0.00")}
        )
        acc2, _ = Account.objects.get_or_create(
            user=user,
            name="HDFC Checking",
            defaults={"balance": Decimal("0.00")}
        )
        accounts = [acc1, acc2]

        # ----------------------------
        # 3) Incomes (idempotent)
        # auto_now_add ignores passed created_at, so we update after create.
        # ----------------------------
        income_sources = ["Salary", "Freelance Project", "Bonus", "Stock Dividend", "Gift from Family"]

        for i in range(10):
            desc = f"{random.choice(income_sources)} #{i+1}"
            amt = Decimal(random.randint(10000, 50000))
            acc = random.choice(accounts)

            inc, made = Income.objects.get_or_create(
                user=user,
                description=desc,  # acts like unique marker for demo
                defaults={"account": acc, "amount": amt},
            )

            if made:
                random_days = random.randint(1, 180)
                Income.objects.filter(pk=inc.pk).update(
                    created_at=timezone.now() - timedelta(days=random_days)
                )

        # ----------------------------
        # 4) Expenses (idempotent)
        # ----------------------------
        expense_items = {
            "Food": ["Groceries", "Dinner at restaurant", "Snacks"],
            "Travel": ["Bus ticket", "Cab fare", "Train pass"],
            "Rent": ["Monthly apartment rent"],
            "Shopping": ["Clothes", "Shoes", "Electronics"],
            "Utilities": ["Electricity bill", "Water bill", "Internet bill"],
            "Entertainment": ["Movie ticket", "Concert", "Streaming subscription"],
            "Health": ["Doctor visit", "Medicine purchase"],
            "Other": ["Random purchase"],
        }

        for i in range(30):
            cat_name = random.choice(list(expense_items.keys()))
            desc = f"{random.choice(expense_items[cat_name])} #{i+1}"
            amt = Decimal(random.randint(100, 5000))
            acc = random.choice(accounts)
            cat = categories[cat_name]

            exp, made = Expense.objects.get_or_create(
                user=user,
                description=desc,  # unique-ish marker
                defaults={
                    "account": acc,
                    "category": cat,
                    "amount": amt,
                },
            )

            if made:
                random_days = random.randint(1, 180)
                Expense.objects.filter(pk=exp.pk).update(
                    created_at=timezone.now() - timedelta(days=random_days)
                )

        # ----------------------------
        # 5) Transfers (idempotent-ish)
        # Transfer has no unique constraint, so we do an exists check.
        # ----------------------------
        for i in range(5):
            amount = Decimal(random.randint(500, 3000))
            exists = Transfer.objects.filter(
                user=user,
                from_account=acc1,
                to_account=acc2,
                amount=amount,
            ).exists()

            if not exists:
                t = Transfer.objects.create(
                    user=user,
                    from_account=acc1,
                    to_account=acc2,
                    amount=amount,
                )
                random_days = random.randint(1, 180)
                Transfer.objects.filter(pk=t.pk).update(
                    created_at=timezone.now() - timedelta(days=random_days)
                )

        # Refresh balances (your model logic updates them)
        acc1.refresh_from_db()
        acc2.refresh_from_db()

        # ✅ Print counts (proof)
        self.stdout.write(self.style.SUCCESS(
            f"✅ Seed done for {user.username} | "
            f"Categories={Category.objects.filter(user=user).count()} | "
            f"Accounts={Account.objects.filter(user=user).count()} | "
            f"Incomes={Income.objects.filter(user=user).count()} | "
            f"Expenses={Expense.objects.filter(user=user).count()} | "
            f"Transfers={Transfer.objects.filter(user=user).count()}"
        ))

        self.stdout.write(self.style.SUCCESS(
            f"Balances -> SBI Savings={acc1.balance}, HDFC Checking={acc2.balance}"
        ))
