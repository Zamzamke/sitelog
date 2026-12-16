"""Creates a demo construction company so you can try the system immediately."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from rest_framework.authtoken.models import Token

from core.models import Company, Material, MaterialBudget, Site, Stage, Worker


class Command(BaseCommand):
    help = "Seed a demo company with sites, stages, materials, budgets and workers"

    def add_arguments(self, parser):
        parser.add_argument("--owner-phone", default="254700000001", help="Your own WhatsApp number to receive summaries")
        parser.add_argument("--foreman-phone", default="254700000002", help="Number that will act as the Kitengela foreman")

    def handle(self, *args, **opts):
        today = timezone.localdate()
        company, _ = Company.objects.get_or_create(
            name="Baraka Builders Ltd", defaults={"owner_name": "Demo Owner", "owner_phone": opts["owner_phone"]})

        user, _ = get_user_model().objects.get_or_create(username="demo")
        # Always (re)set these so re-running seed_demo restores a working demo login.
        user.is_active = user.is_staff = user.is_superuser = True
        user.set_password("demo1234")
        user.save()
        company.members.add(user)
        token, _ = Token.objects.get_or_create(user=user)

        materials = {}
        for name, unit, aliases in [
            ("Cement", "bags", "simiti, cement bags"),
            ("Sand", "tonnes", "mchanga"),
            ("Ballast", "tonnes", "kokoto, aggregate"),
            ("Steel bars", "pieces", "nondo, rebar, Y12, Y16"),
            ("Machine-cut stones", "pieces", "mawe, blocks, stones"),
        ]:
            materials[name], _ = Material.objects.get_or_create(company=company, name=name, defaults={"unit": unit, "aliases": aliases})

        plans = [
            ("Kitengela Apartments", "kitengela, plot 14", "Kitengela", [
                ("Foundation", -60, -30, 100), ("Ground floor slab", -30, -10, 100),
                ("First floor walling", -10, 5, 40), ("First floor slab", 5, 20, 0), ("Roofing", 20, 40, 0)],
             {"Cement": 1200, "Sand": 150, "Ballast": 180, "Steel bars": 900, "Machine-cut stones": 12000}),
            ("Ruiru Maisonettes", "ruiru", "Ruiru", [
                ("Excavation", -20, -12, 100), ("Foundation", -12, -2, 70), ("Walling", -2, 20, 0)],
             {"Cement": 600, "Sand": 80, "Ballast": 90, "Machine-cut stones": 6000}),
            ("Syokimau Warehouse", "syokimau, warehouse", "Syokimau", [
                ("Site clearing", -5, 2, 50), ("Foundation", 2, 20, 0)],
             {"Cement": 900, "Steel bars": 1200}),
        ]
        sites = []
        for name, aliases, loc, stages, budgets in plans:
            site, _ = Site.objects.get_or_create(company=company, name=name, defaults={
                "aliases": aliases, "location": loc, "start_date": today - timedelta(days=60),
                "planned_end_date": today + timedelta(days=60)})
            for i, (sname, start, end, pct) in enumerate(stages):
                Stage.objects.get_or_create(site=site, name=sname, defaults={
                    "order": i, "planned_start": today + timedelta(days=start),
                    "planned_end": today + timedelta(days=end), "percent_complete": pct})
            for mname, qty in budgets.items():
                MaterialBudget.objects.get_or_create(site=site, material=materials[mname], defaults={"planned_quantity": qty})
            sites.append(site)

        for name, phone, site in [
            ("Juma (foreman)", opts["foreman_phone"], sites[0]),
            ("Wanjiku (supervisor)", "254700000003", sites[1]),
            ("Otieno (foreman)", "254700000004", sites[2]),
        ]:
            Worker.objects.update_or_create(phone=phone, defaults={"company": company, "name": name, "default_site": site})

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"  Admin:  /admin/  user=demo  password=demo1234")
        self.stdout.write(f"  API token: {token.key}")
        self.stdout.write(f"  Owner phone: {company.owner_phone}   Kitengela foreman: {opts['foreman_phone']}")
