from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from django.utils import timezone

from django.db.models import Sum

from api.models import AlertaStock, Cotizacion, DetalleEntrada, Lote, Movimiento, Producto, Stock, Usuario


class CargarDemoTests(TestCase):
    client_class = APIClient
    def test_carga_datos_coherentes_y_no_duplica(self):
        call_command("cargar_demo", verbosity=0)
        call_command("cargar_demo", verbosity=0)  # la segunda vez no debe duplicar nada

        self.assertEqual(Producto.objects.count(), 10)
        self.assertEqual(Usuario.objects.count(), 3)
        self.assertTrue(Usuario.objects.get(email="vendedor@cognistock.cl").check_password("password"))
        estados = dict(Cotizacion.objects.filter(numero__startswith="COT").values_list("numero", "estado__codigo"))
        self.assertEqual(estados, {"COT-2026-001": "RECIBIDA", "COT-2026-002": "APROBADA", "COT-2026-003": "REGISTRADA"})
        self.assertEqual(Stock.objects.get(producto__codigo="CLA-01").cantidad, 15)
        hoy = timezone.localdate()
        self.assertEqual(Movimiento.objects.filter(fecha__date=hoy).count(), 7 + 5)  # 7 productos recibidos + 5 salidas
        # Historia: 5 meses anteriores, cada uno con su compra RECIBIDA y todo vendido.
        historia = Cotizacion.objects.filter(numero__startswith="HIS")
        self.assertEqual(historia.count(), 5)
        self.assertFalse(historia.exclude(estado__codigo="RECIBIDA").exists())
        self.assertFalse(Movimiento.objects.filter(fecha__date__gt=hoy).exists())
        self.assertEqual(Movimiento.objects.exclude(fecha__date=hoy).filter(fecha__date__gte=hoy.replace(day=1)).count(), 0)
        self.assertTrue(AlertaStock.objects.filter(producto__codigo="CLA-01", estado="ACTIVA").exists())
        self.assertFalse(Producto.objects.filter(ubicacion__isnull=True).exists())
        self.assertTrue(Lote.objects.filter(producto__codigo="PIN-01", fecha_vencimiento__isnull=False).exists())
        # El stock de cada producto es la suma de sus lotes.
        for producto in Producto.objects.select_related("stock"):
            lotes = producto.lotes.aggregate(total=Sum("cantidad_actual"))["total"] or 0
            self.assertEqual(producto.stock.cantidad, lotes, producto.codigo)

    def test_login_con_usuario_o_email(self):
        call_command("cargar_demo", verbosity=0)
        for texto in ("vendedor", "vendedor@cognistock.cl", "Vendedor"):
            r = self.client.post("/api/auth/login/", {"email": texto, "password": "password"}, content_type="application/json")
            self.assertEqual(r.status_code, 200, texto)
        r = self.client.post("/api/auth/login/", {"email": "nadie", "password": "password"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)


    def test_indicadores_del_negocio(self):
        call_command("cargar_demo", verbosity=0)
        self.client.force_authenticate(Usuario.objects.get(email="encargado@cognistock.cl"))
        datos = self.client.get("/api/resumen/negocio/").json()
        self.assertEqual(len(datos["meses"]), 6)
        # Cada mes de la historia invierte más que el anterior y vende lo mismo que compra.
        historia = datos["meses"][:5]
        self.assertTrue(all(a["inversion"] < b["inversion"] for a, b in zip(historia, historia[1:])))
        self.assertTrue(all(m["entradas"] == m["salidas"] for m in historia))
        # Inversión de hoy = las dos entradas de la demo al costo de su cotización.
        esperado = sum(d.cantidad * d.entrada.cotizacion.detalles.get(producto=d.producto).precio_unitario
                       for d in DetalleEntrada.objects.filter(entrada__cotizacion__numero__startswith="COT"))
        self.assertEqual(datos["periodos"]["hoy"]["inversion"]["actual"], int(esperado))
        self.assertEqual(datos["periodos"]["hoy"]["salidas"]["actual"], 4 + 85 + 10 + 5 + 3)
        self.assertGreater(datos["valor_inventario"], 0)
        self.assertLessEqual(len(datos["mas_vendidos"]), 5)

    def test_indicadores_requieren_sesion(self):
        self.assertEqual(self.client.get("/api/resumen/negocio/").status_code, 401)
        call_command("cargar_demo", verbosity=0)
        self.client.force_authenticate(Usuario.objects.get(email="vendedor@cognistock.cl"))
        self.assertEqual(self.client.get("/api/resumen/negocio/").status_code, 403)  # propuesta RB-P14
