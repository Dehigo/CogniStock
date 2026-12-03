"""Agente IA de inventario (RF-11) con LangChain + Groq.

El agente solo usa las tools de TOOLS: consultan datos o proponen una reposición que una persona
debe aceptar. Ninguna tool cambia stock ni registra entradas o salidas (RB-007, RNF-08).
Cada tool usada queda en ejecuciones_tool_agente y cada llamada a Groq en llamadas_api_externa.
"""

import time

from django.conf import settings
from django.db.models import F, Q
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq

from api.models import (
    ConversacionAgente,
    EjecucionToolAgente,
    LlamadaApiExterna,
    Lote,
    Movimiento,
    Producto,
    RecomendacionReposicion,
)
from api.indicadores import calcular_indicadores
from api.permissions import gestiona_inventario
from api.servicio_inventario import limite_aviso_vencimiento

MAX_PASOS = 8  # máximo de idas y vueltas con el modelo por pregunta
LIMITE_RESULTADOS = 15

INSTRUCCIONES = """Eres el asistente de inventario de CogniStock. Respondes en español, breve y con datos concretos.
Escribe en texto plano, sin Markdown ni tablas: usa frases cortas o líneas que empiecen con "- ".
Usa siempre las herramientas para obtener datos; nunca inventes productos, cantidades ni fechas.
No puedes registrar entradas, salidas ni cambiar stock. Si te lo piden, explica que debe hacerlo una persona
desde la pantalla correspondiente. Si conviene reponer un producto, usa proponer_reposicion: la propuesta
queda pendiente hasta que un encargado la acepte. Para preguntas sobre cómo va el negocio (inversión, ventas,
meses anteriores, qué se vende más, qué está detenido) usa indicadores_negocio y da los montos en pesos."""


class AgenteNoDisponible(Exception):
    pass


def _producto(producto):
    stock = getattr(producto, "stock", None)  # None si el producto aún no tiene fila de stock
    return {
        "codigo": producto.codigo,
        "nombre": producto.nombre,
        "categoria": producto.categoria.nombre if producto.categoria else None,
        "stock_actual": stock.cantidad if stock else 0,
        "stock_minimo": producto.stock_minimo,
        "activo": producto.activo,
    }


@tool
def buscar_productos(texto: str) -> list:
    """Busca productos por nombre o código y devuelve su stock actual y mínimo."""
    productos = Producto.objects.select_related("categoria", "stock").order_by("nombre")
    productos = productos.filter(Q(nombre__icontains=texto) | Q(codigo__icontains=texto))
    return [_producto(p) for p in productos[:LIMITE_RESULTADOS]]


@tool
def productos_stock_bajo() -> list:
    """Lista los productos activos cuyo stock está bajo su stock mínimo, del más crítico al menos crítico."""
    productos = Producto.objects.select_related("categoria", "stock").order_by("stock__cantidad")
    productos = productos.filter(activo=True, stock__cantidad__lt=F("stock_minimo"))
    return [_producto(p) for p in productos[:LIMITE_RESULTADOS]]


@tool
def ultimos_movimientos(codigo_producto: str = "", limite: int = 10) -> list:
    """Devuelve las últimas entradas y salidas, opcionalmente de un producto por su código."""
    movimientos = Movimiento.objects.select_related("producto", "usuario").order_by("-fecha")
    if codigo_producto:
        movimientos = movimientos.filter(producto__codigo__iexact=codigo_producto)
    limite = max(1, min(int(limite), LIMITE_RESULTADOS))
    return [
        {
            "fecha": m.fecha.isoformat(timespec="minutes"),
            "tipo": m.tipo,
            "producto": m.producto.nombre,
            "cantidad": m.cantidad,
            "usuario": m.usuario.nombre,
        }
        for m in movimientos[:limite]
    ]


@tool
def lotes_por_vencer() -> list:
    """Lista los lotes con unidades que ya vencieron o vencen pronto, con su ubicación en la bodega."""
    lotes = Lote.objects.select_related("producto__ubicacion").order_by("fecha_vencimiento")
    lotes = lotes.filter(cantidad_actual__gt=0, fecha_vencimiento__lte=limite_aviso_vencimiento())
    return [
        {
            "producto": l.producto.nombre,
            "ubicacion": l.producto.ubicacion.nombre if l.producto.ubicacion else None,
            "vence": l.fecha_vencimiento.isoformat(),
            "unidades": l.cantidad_actual,
        }
        for l in lotes[:LIMITE_RESULTADOS]
    ]


@tool
def proponer_reposicion(codigo_producto: str, cantidad: int, justificacion: str) -> dict:
    """Propone reponer un producto. No compra ni cambia stock: crea una propuesta que un encargado acepta o descarta."""
    # Solo valida. La propuesta se guarda en _ejecutar_tool, que conoce la conversación.
    producto = Producto.objects.filter(codigo__iexact=codigo_producto, activo=True).first()
    if producto is None:
        return {"error": f"No existe un producto activo con código {codigo_producto}."}
    if int(cantidad) <= 0:
        return {"error": "La cantidad sugerida debe ser mayor que 0."}
    return {"producto_id": producto.id, "producto": producto.nombre, "cantidad": int(cantidad), "justificacion": justificacion}


@tool
def indicadores_negocio() -> dict:
    """Cómo va el negocio: inversión en compras (pesos) y unidades vendidas de hoy, 7 y 30 días comparadas con el
    período anterior (variacion en %), los últimos 6 meses, valor del inventario, los más vendidos con sus días de
    cobertura (para cuántos días alcanza el stock) y el stock sin ventas en 30 días."""
    return calcular_indicadores()


TOOLS = {
    t.name: t
    for t in (
        buscar_productos, productos_stock_bajo, ultimos_movimientos, lotes_por_vencer, proponer_reposicion, indicadores_negocio
    )
}
SOLO_GESTION = {"indicadores_negocio"}  # tienen montos: solo administrador o encargado


def tools_permitidas(usuario):
    """Las tools que puede usar el agente para este usuario. El usuario operativo no ve montos del negocio."""
    if gestiona_inventario(usuario):
        return TOOLS
    return {nombre: t for nombre, t in TOOLS.items() if nombre not in SOLO_GESTION}


def crear_modelo():
    if not settings.GROQ_API_KEY:
        raise AgenteNoDisponible("El agente no está configurado: falta GROQ_API_KEY en el .env del backend.")
    return ChatGroq(model=settings.GROQ_MODEL, api_key=settings.GROQ_API_KEY, temperature=0, timeout=30)


def _invocar(modelo, mensajes, usuario):
    """Llama a Groq y deja registrada la llamada, haya funcionado o no."""
    inicio = time.monotonic()
    respuesta, error = None, None
    try:
        respuesta = modelo.invoke(mensajes)
    except Exception as e:
        error = e

    LlamadaApiExterna.objects.create(
        servicio="GROQ",
        endpoint="chat/completions",
        metodo="POST",
        estado_http=None if error else 200,
        exito=error is None,
        mensaje_error=str(error or "")[:500],
        duracion_ms=int((time.monotonic() - inicio) * 1000),
        usuario=usuario,
    )
    if error:
        raise AgenteNoDisponible("El servicio de IA no respondió. Intenta de nuevo en unos minutos.") from error
    return respuesta


def guardar_propuesta(producto_id, cantidad, justificacion, conversacion=None):
    """Crea una propuesta de reposición PROPUESTA. Si el producto ya tiene una pendiente, devuelve esa (no duplica)."""
    pendiente = RecomendacionReposicion.objects.filter(
        producto_id=producto_id, estado=RecomendacionReposicion.Estado.PROPUESTA
    ).first()
    return pendiente or RecomendacionReposicion.objects.create(
        producto_id=producto_id, cantidad_sugerida=cantidad, justificacion=justificacion, conversacion=conversacion
    )


def _ejecutar_tool(conversacion, llamada, permitidas=TOOLS):
    nombre, argumentos = llamada["name"], llamada.get("args") or {}
    if nombre not in permitidas:  # el modelo pidió algo fuera de la lista: se rechaza y queda registrado (CA-06)
        EjecucionToolAgente.objects.create(
            conversacion=conversacion, tool=nombre[:80], parametros=argumentos, permitido=False, motivo_rechazo="Tool no permitida."
        )
        return {"error": f"La herramienta {nombre} no está permitida."}

    try:
        resultado = TOOLS[nombre].invoke(argumentos)
    except Exception as error:
        resultado = {"error": f"No se pudo ejecutar {nombre}: {error}"}

    if nombre == "proponer_reposicion" and "error" not in resultado:
        recomendacion = guardar_propuesta(
            resultado["producto_id"], resultado["cantidad"], resultado["justificacion"] or "Propuesta del agente.", conversacion
        )
        resultado = {**resultado, "recomendacion_id": recomendacion.id, "estado": "PROPUESTA"}

    EjecucionToolAgente.objects.create(
        conversacion=conversacion, tool=nombre, parametros=argumentos, resultado=resultado, permitido=True
    )
    return resultado


def consultar(usuario, pregunta, modelo=None):
    """Responde una pregunta usando solo las tools permitidas. Devuelve la ConversacionAgente guardada."""
    modelo = modelo or crear_modelo()
    conversacion = ConversacionAgente.objects.create(usuario=usuario, pregunta=pregunta, modelo=modelo.model_name)
    permitidas = tools_permitidas(usuario)
    con_tools = modelo.bind_tools(list(permitidas.values()))
    mensajes = [SystemMessage(INSTRUCCIONES), HumanMessage(pregunta)]
    tokens = 0

    # Se repite: el modelo pide herramientas, se las damos, y así hasta que responde con texto.
    for _ in range(MAX_PASOS):
        respuesta = _invocar(con_tools, mensajes, usuario)
        tokens += (respuesta.usage_metadata or {}).get("total_tokens", 0)
        mensajes.append(respuesta)
        if not respuesta.tool_calls:
            conversacion.respuesta = respuesta.content
            break
        for llamada in respuesta.tool_calls:
            resultado = _ejecutar_tool(conversacion, llamada, permitidas)
            mensajes.append(ToolMessage(content=str(resultado), tool_call_id=llamada["id"]))
    else:
        # Se acabaron las vueltas: una última llamada sin herramientas para que responda con lo que ya sabe.
        mensajes.append(HumanMessage("Ya no puedes usar más herramientas. Responde con la información que ya tienes."))
        respuesta = _invocar(modelo, mensajes, usuario)
        tokens += (respuesta.usage_metadata or {}).get("total_tokens", 0)
        conversacion.respuesta = respuesta.content

    conversacion.tokens_usados = tokens or None
    conversacion.save(update_fields=["respuesta", "tokens_usados"])
    return conversacion
