from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from api.models import BitacoraAuditoria, Rol, Usuario

CLAVE = "clave-segura-123"


class LoginTests(TestCase):
    """CP-01 y CP-02: inicio y cierre de sesión (RF-01)."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_catalogos", verbosity=0)
        cls.usuario = Usuario.objects.create_user(
            email="encargado@cognistock.cl", password=CLAVE, nombre="Encargado",
            rol=Rol.objects.get(nombre=Rol.ENCARGADO),
        )

    def setUp(self):
        cache.clear()  # el límite de intentos de login se guarda en la caché
        self.client = APIClient()

    def login(self, email, password):
        return self.client.post("/api/auth/login/", {"email": email, "password": password}, format="json")

    def test_login_correcto_entrega_token_y_rol(self):
        r = self.login("encargado@cognistock.cl", CLAVE)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["token"])
        self.assertTrue(BitacoraAuditoria.objects.filter(accion="LOGIN", usuario=self.usuario).exists())

    def test_login_incorrecto_no_revela_si_la_cuenta_existe(self):
        clave_mala = self.login("encargado@cognistock.cl", "otra-clave")
        no_existe = self.login("nadie@cognistock.cl", CLAVE)
        self.assertEqual(clave_mala.status_code, 400)
        self.assertEqual(clave_mala.data, no_existe.data)  # el mismo mensaje en los dos casos
        self.assertEqual(BitacoraAuditoria.objects.filter(accion="LOGIN_FALLIDO").count(), 2)

    def test_usuario_inactivo_no_entra(self):
        self.usuario.is_active = False
        self.usuario.save()
        self.assertEqual(self.login("encargado@cognistock.cl", CLAVE).status_code, 400)

    def test_sin_token_no_hay_acceso_y_logout_invalida_el_token(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

        token = self.login("encargado@cognistock.cl", CLAVE).data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_limite_de_intentos_de_login(self):
        for _ in range(10):
            self.login("encargado@cognistock.cl", "otra-clave")
        self.assertEqual(self.login("encargado@cognistock.cl", CLAVE).status_code, 429)


class PermisosPorRolTests(TestCase):
    """Cada rol solo hace lo que le corresponde (RF-02, RNF de seguridad)."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_catalogos", verbosity=0)
        cls.usuarios = {
            nombre: Usuario.objects.create_user(
                email=f"{nombre}@cognistock.cl", password=CLAVE, nombre=nombre, rol=Rol.objects.get(nombre=rol),
            )
            for nombre, rol in (
                ("admin", Rol.ADMINISTRADOR), ("encargado", Rol.ENCARGADO), ("vendedor", Rol.OPERATIVO),
            )
        }

    def como(self, nombre):
        cliente = APIClient()
        cliente.force_authenticate(self.usuarios[nombre])
        return cliente

    def test_solo_el_administrador_gestiona_usuarios_bitacora_y_parametros(self):
        for url in ("/api/usuarios/", "/api/bitacora/", "/api/parametros/"):
            self.assertEqual(self.como("admin").get(url).status_code, 200, url)
            self.assertEqual(self.como("encargado").get(url).status_code, 403, url)
            self.assertEqual(self.como("vendedor").get(url).status_code, 403, url)

    def test_el_vendedor_consulta_pero_no_modifica_el_inventario(self):
        vendedor = self.como("vendedor")
        self.assertEqual(vendedor.get("/api/productos/").status_code, 200)
        self.assertEqual(vendedor.post("/api/productos/", {"codigo": "X-1", "nombre": "X"}, format="json").status_code, 403)
        self.assertEqual(vendedor.post("/api/categorias/", {"nombre": "Nueva"}, format="json").status_code, 403)
        self.assertEqual(vendedor.post("/api/cotizaciones/", {}, format="json").status_code, 403)
        self.assertEqual(vendedor.get("/api/movimientos/").status_code, 200)  # leer sí puede

    def test_el_vendedor_puede_registrar_salidas(self):
        # Llega a la validación (400 por datos vacíos), no se rechaza por permiso (403).
        self.assertEqual(self.como("vendedor").post("/api/salidas/", {}, format="json").status_code, 400)

    def test_el_encargado_gestiona_el_inventario(self):
        encargado = self.como("encargado")
        self.assertEqual(encargado.post("/api/categorias/", {"nombre": "Nueva"}, format="json").status_code, 201)
        self.assertEqual(encargado.post("/api/productos/", {"codigo": "X-1", "nombre": "X"}, format="json").status_code, 201)
        self.assertEqual(encargado.get("/api/movimientos/").status_code, 200)

    def test_el_administrador_no_puede_desactivarse_a_si_mismo(self):
        admin = self.usuarios["admin"]
        self.assertEqual(self.como("admin").delete(f"/api/usuarios/{admin.id}/").status_code, 400)

    def test_al_desactivar_un_usuario_pierde_su_sesion(self):
        cliente = APIClient()
        token = cliente.post("/api/auth/login/", {"email": "vendedor@cognistock.cl", "password": CLAVE}, format="json").data["token"]
        cliente.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(cliente.get("/api/auth/me/").status_code, 200)

        self.como("admin").delete(f"/api/usuarios/{self.usuarios['vendedor'].id}/")
        self.assertEqual(cliente.get("/api/auth/me/").status_code, 401)
