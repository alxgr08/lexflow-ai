"""Generate a SYNTHETIC labelled corpus of Spanish legal/administrative documents.

Every name, company, number and case in the output is fictitious. The corpus exists
only to train and evaluate the prototype classifier; it is not real data.

Each category has 4 templates. Templates are written independently so the evaluation
can hold out whole templates (unseen document layouts) instead of only unseen samples.

Usage:  python datasets/synthetic/generate.py  [--per-template 60] [--seed 2026]
"""

import argparse
import csv
import random
from collections.abc import Callable
from pathlib import Path

OUT = Path(__file__).with_name("documents.csv")

FIRST = ["Ana", "Luis", "María", "Jorge", "Rosa", "Carlos", "Lucía", "Miguel", "Elena", "Raúl", "Sofía", "Diego",
         "Patricia", "Andrés", "Carmen", "Javier", "Valeria", "Óscar", "Gabriela", "Fernando", "Daniela", "Hugo"]
LAST = ["Quispe", "Flores", "Mendoza", "Rojas", "Castillo", "Vargas", "Huamán", "Torres", "Ramírez", "Salazar",
        "Paredes", "Chávez", "Gutiérrez", "Delgado", "Ríos", "Campos", "Navarro", "Medina", "Cáceres", "Alarcón"]
COMPANIES = ["Constructora Andina del Sur S.A.C.", "Inversiones Río Blanco S.A.", "Servicios Integrales Pacífico E.I.R.L.",
             "Agroindustrias Valle Verde S.A.A.", "Tecnologías Nexo Perú S.A.C.", "Transportes Huáscar S.R.L.",
             "Inmobiliaria Los Cedros S.A.", "Consorcio Vial Altiplano", "Distribuidora Santa Rosa S.A.C.",
             "Minera Cerro Azul S.A.", "Clínica San Gabriel S.A.C.", "Municipalidad Distrital de Villa Esperanza"]
CITIES = ["Lima", "Arequipa", "Trujillo", "Cusco", "Piura", "Chiclayo", "Huancayo", "Iquitos", "Tacna", "Puno"]
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre",
          "noviembre", "diciembre"]
CENTER = ["el Centro de Arbitraje", "la institución arbitral", "el Centro de Conciliación", "el Centro"]

SHARED_NOISE = [
    "Página {n} de {m}.",
    "Se adjuntan copias simples de los documentos mencionados.",
    "Sin otro particular, quedamos a la espera de su pronta respuesta.",
    "El presente documento consta de {m} folios debidamente numerados.",
    "Para cualquier consulta, comunicarse al correo {mail}.",
    "{city}, {date}.",
    "Domicilio: Av. {last} N.° {n}{n}, {city}.",
    "Documento firmado digitalmente.",
    "Se deja constancia de que la información consignada es veraz.",
    "Copia para conocimiento de las partes.",
]


class Gen:
    def __init__(self, seed: int) -> None:
        self.r = random.Random(seed)

    def pick(self, items: list[str]) -> str:
        return self.r.choice(items)

    def person(self) -> str:
        return f"{self.pick(FIRST)} {self.pick(LAST)} {self.pick(LAST)}"

    def company(self) -> str:
        return self.pick(COMPANIES)

    def party(self) -> str:
        return self.person() if self.r.random() < 0.5 else self.company()

    def city(self) -> str:
        return self.pick(CITIES)

    def date(self) -> str:
        return f"{self.r.randint(1, 28)} de {self.pick(MONTHS)} de {self.r.randint(2021, 2026)}"

    def amount(self) -> str:
        value = self.r.randint(1, 900) * 1000 + self.r.choice([0, 500])
        return self.pick([f"S/ {value:,.2f}", f"US$ {value:,.2f}", f"{value:,} soles"])

    def case(self) -> str:
        return f"{self.r.randint(1, 999):04d}-{self.r.randint(2021, 2026)}-{self.pick(['ARB', 'CC', 'EXP', 'JPRD'])}"

    def dni(self) -> str:
        return f"{self.r.randint(10_000_000, 79_999_999)}"

    def ruc(self) -> str:
        return f"20{self.r.randint(100_000_000, 999_999_999)}"

    def mail(self) -> str:
        return f"{self.pick(FIRST).lower()}.{self.pick(LAST).lower()}@ejemplo.pe".replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")

    def opt(self, text: str, p: float = 0.6) -> str:
        return text if self.r.random() < p else ""

    def noise(self, k: int) -> list[str]:
        lines = self.r.sample(SHARED_NOISE, k)
        n, m = self.r.randint(1, 9), self.r.randint(2, 15)
        return [line.format(n=n, m=m, mail=self.mail(), city=self.city(), date=self.date(), last=self.pick(LAST))
                for line in lines]


# --------------------------------------------------------------------------- contrato
def contrato_locacion(g: Gen) -> list[str]:
    return [
        g.pick(["CONTRATO DE LOCACIÓN DE SERVICIOS", "Contrato de Locación de Servicios Profesionales"]),
        f"Conste por el presente documento el contrato que celebran, de una parte, {g.company()}, con RUC N.° {g.ruc()}, "
        f"a quien en adelante se denominará EL COMITENTE; y de la otra parte, {g.person()}, identificado con DNI N.° {g.dni()}, "
        "a quien se denominará EL LOCADOR, en los términos y condiciones siguientes:",
        "CLÁUSULA PRIMERA: OBJETO. EL LOCADOR se obliga a prestar sus servicios de "
        + g.pick(["asesoría contable", "consultoría legal", "soporte informático", "diseño de procesos", "capacitación"]) + ".",
        f"CLÁUSULA SEGUNDA: CONTRAPRESTACIÓN. EL COMITENTE pagará la suma de {g.amount()} mensuales, previa emisión del recibo por honorarios.",
        f"CLÁUSULA TERCERA: PLAZO. El presente contrato tendrá una vigencia de {g.r.randint(2, 24)} meses contados desde su suscripción.",
        g.opt("CLÁUSULA CUARTA: El presente contrato no genera vínculo laboral entre las partes."),
        g.opt("CLÁUSULA QUINTA: SOLUCIÓN DE CONTROVERSIAS. Toda controversia derivada del presente contrato será resuelta mediante arbitraje de derecho.", 0.5),
        f"En señal de conformidad, las partes suscriben el presente contrato en la ciudad de {g.city()}, el {g.date()}.",
    ]


def contrato_arrendamiento(g: Gen) -> list[str]:
    return [
        g.pick(["CONTRATO DE ARRENDAMIENTO", "Contrato de Arrendamiento de Inmueble"]),
        f"Intervienen {g.person()} en calidad de ARRENDADOR y {g.party()} en calidad de ARRENDATARIO.",
        f"PRIMERA: EL ARRENDADOR es propietario del inmueble ubicado en Jr. {g.pick(LAST)} N.° {g.r.randint(100, 999)}, distrito de {g.city()}.",
        f"SEGUNDA: Por el presente contrato, EL ARRENDADOR da en arrendamiento el inmueble descrito, por una renta mensual de {g.amount()}.",
        f"TERCERA: La renta será pagada por adelantado dentro de los primeros {g.r.randint(3, 10)} días de cada mes.",
        f"CUARTA: EL ARRENDATARIO entrega una garantía equivalente a {g.r.randint(1, 3)} meses de renta.",
        g.opt("QUINTA: Queda prohibido el subarriendo total o parcial del inmueble sin autorización escrita."),
        g.opt("SEXTA: Al vencimiento del plazo, EL ARRENDATARIO devolverá el inmueble en el mismo estado en que lo recibió."),
        g.opt("Las partes se someten a la cláusula de allanamiento futuro prevista en la ley.", 0.4),
        f"Firmado en {g.city()}, a los {g.date()}.",
    ]


def contrato_compraventa(g: Gen) -> list[str]:
    return [
        g.pick(["CONTRATO DE COMPRAVENTA", "Contrato Privado de Compraventa de Bienes"]),
        f"Celebran el presente contrato {g.party()}, en calidad de VENDEDOR, y {g.party()}, en calidad de COMPRADOR.",
        "PRIMERA: EL VENDEDOR transfiere en propiedad a favor de EL COMPRADOR "
        + g.pick(["un vehículo usado", "un lote de maquinaria industrial", "un terreno urbano", "equipos de cómputo", "mercadería diversa"]) + ".",
        f"SEGUNDA: El precio pactado asciende a {g.amount()}, que será cancelado {g.pick(['al contado', 'en tres cuotas', 'mediante transferencia bancaria'])}.",
        "TERCERA: EL VENDEDOR declara que el bien se encuentra libre de cargas, gravámenes y medidas judiciales.",
        g.opt("CUARTA: La entrega del bien se realizará a la firma del presente documento."),
        g.opt("QUINTA: Los gastos notariales y registrales serán asumidos por EL COMPRADOR."),
        f"Ambas partes firman en señal de conformidad en {g.city()}, el {g.date()}.",
    ]


def contrato_obra(g: Gen) -> list[str]:
    return [
        g.pick(["CONTRATO DE EJECUCIÓN DE OBRA", "CONTRATO DE OBRA A SUMA ALZADA"]),
        f"Conste por el presente documento el contrato de obra que celebran {g.company()} (LA ENTIDAD) y {g.company()} (EL CONTRATISTA).",
        "CLÁUSULA PRIMERA: OBJETO DEL CONTRATO. EL CONTRATISTA se obliga a ejecutar la obra "
        + g.pick(["de mejoramiento de la vía vecinal", "de construcción del local comunal", "de instalación del sistema de agua potable", "de rehabilitación del puente peatonal"]) + ".",
        f"CLÁUSULA SEGUNDA: MONTO CONTRACTUAL. El monto total asciende a {g.amount()}, incluidos los impuestos de ley.",
        f"CLÁUSULA TERCERA: PLAZO DE EJECUCIÓN. El plazo es de {g.r.randint(60, 360)} días calendario.",
        "CLÁUSULA CUARTA: GARANTÍAS. EL CONTRATISTA entrega la carta fianza de fiel cumplimiento.",
        g.opt("CLÁUSULA QUINTA: PENALIDADES. En caso de retraso injustificado se aplicará una penalidad diaria."),
        g.opt("CLÁUSULA SEXTA: Las controversias se resolverán mediante conciliación y/o arbitraje.", 0.7),
        f"Suscrito en {g.city()}, {g.date()}.",
    ]


# ------------------------------------------------------------- solicitud de arbitraje
def arb_peticion(g: Gen) -> list[str]:
    return [
        g.pick(["SOLICITUD DE ARBITRAJE", "PETICIÓN DE ARBITRAJE"]),
        f"Señores de {g.pick(CENTER)}:",
        f"{g.company()}, con RUC N.° {g.ruc()}, debidamente representada por {g.person()}, nos presentamos y decimos:",
        f"Que, al amparo del convenio arbitral contenido en la cláusula {g.pick(['décima', 'décimo segunda', 'vigésima'])} del contrato suscrito con "
        f"{g.company()}, solicitamos el inicio de un proceso arbitral.",
        f"I. PRETENSIONES: Que se ordene a la demandada el pago de {g.amount()} por concepto de valorizaciones impagas.",
        "II. FUNDAMENTOS: La parte contraria ha incumplido sus obligaciones contractuales pese a los requerimientos efectuados.",
        f"III. DESIGNACIÓN DE ÁRBITRO: Designamos como árbitro de parte al abogado {g.person()}.",
        g.opt("IV. Se adjunta el comprobante de pago de la tasa de presentación de la solicitud."),
        "Por lo expuesto, solicitamos admitir la presente solicitud de arbitraje y correr traslado a la parte emplazada.",
    ]


def arb_designacion(g: Gen) -> list[str]:
    return [
        "SOLICITUD DE INICIO DE ARBITRAJE Y DESIGNACIÓN DE ÁRBITRO",
        f"Sumilla: Solicita arbitraje institucional. Parte solicitante: {g.party()}.",
        f"Parte emplazada: {g.company()}, con domicilio en {g.city()}.",
        "Convenio arbitral: las partes pactaron someter sus controversias a un arbitraje de derecho, administrado por una institución arbitral.",
        f"Cuantía estimada de la controversia: {g.amount()}.",
        "Solicitamos que el tribunal arbitral esté conformado por tres árbitros.",
        f"Proponemos como árbitro a {g.person()}, cuya declaración de aceptación se adjunta.",
        g.opt("Asimismo, solicitamos que la secretaría arbitral notifique la presente solicitud a la contraparte."),
        "Breve descripción de la controversia: discrepancias sobre la liquidación final del contrato y la aplicación de penalidades.",
    ]


def arb_emergencia(g: Gen) -> list[str]:
    return [
        g.pick(["SOLICITUD DE ARBITRAJE DE EMERGENCIA", "SOLICITUD DE ÁRBITRO DE EMERGENCIA Y MEDIDA CAUTELAR"]),
        f"Solicitante: {g.company()}. Contraparte: {g.company()}.",
        "Solicitamos la designación de un árbitro de emergencia antes de la constitución del tribunal arbitral.",
        f"Medida solicitada: suspender la ejecución de la carta fianza por {g.amount()}.",
        "Fundamento de urgencia: la ejecución inminente causaría un daño irreparable.",
        "Nos comprometemos a presentar la solicitud de arbitraje dentro del plazo reglamentario.",
        g.opt("Se adjunta copia del contrato que contiene el convenio arbitral."),
    ]


def arb_carta(g: Gen) -> list[str]:
    return [
        f"{g.city()}, {g.date()}",
        f"Señores {g.pick(CENTER)}",
        "Asunto: Solicitamos inicio de arbitraje",
        f"De nuestra consideración: Por medio de la presente, {g.party()} solicita formalmente el inicio de un arbitraje contra "
        f"{g.party()}, conforme al convenio arbitral pactado en el contrato de fecha {g.date()}.",
        f"La controversia versa sobre {g.pick(['la resolución del contrato', 'el pago de mayores gastos generales', 'la ampliación de plazo denegada', 'la indemnización por daños'])}.",
        f"Pretendemos el pago de {g.amount()} más intereses legales, costos y costas del arbitraje.",
        "Agradeceremos se sirvan tramitar la presente petición conforme al reglamento de arbitraje vigente.",
        "Atentamente,",
        g.person(),
    ]


# ---------------------------------------------------------- solicitud de conciliación
def conc_dinero(g: Gen) -> list[str]:
    return [
        "SOLICITUD DE CONCILIACIÓN",
        f"Señor Director de {g.pick(CENTER)}:",
        f"Yo, {g.person()}, identificado con DNI N.° {g.dni()}, con domicilio en {g.city()}, solicito se invite a conciliar a "
        f"{g.party()}.",
        f"Materia a conciliar: obligación de dar suma de dinero ascendente a {g.amount()}.",
        "Hechos: el invitado no ha cumplido con devolver el préstamo otorgado en la fecha pactada.",
        "Pretensión: que el invitado cumpla con pagar la deuda en su totalidad.",
        g.opt("Solicito que se fije fecha para la audiencia de conciliación y se notifique a la parte invitada."),
        "Adjunto copia de mi documento de identidad y de los documentos que sustentan mi pretensión.",
    ]


def conc_desalojo(g: Gen) -> list[str]:
    return [
        g.pick(["SOLICITUD DE CONCILIACIÓN EXTRAJUDICIAL", "Solicitud para Conciliación Extrajudicial"]),
        f"Solicitante: {g.person()}. Invitado: {g.person()}.",
        "Materia: desalojo por vencimiento de contrato y pago de arriendos.",
        f"El solicitante es propietario del inmueble ubicado en {g.city()}, el cual fue arrendado al invitado.",
        f"El invitado adeuda {g.r.randint(2, 12)} meses de renta y se niega a desocupar el inmueble.",
        "Pretensión: que el invitado restituya el inmueble y pague las rentas adeudadas.",
        "Solicito se programe la audiencia de conciliación conforme a la Ley de Conciliación.",
    ]


def conc_alimentos(g: Gen) -> list[str]:
    return [
        "SOLICITUD DE CONCILIACIÓN",
        f"Datos de la solicitante: {g.person()}, DNI {g.dni()}.",
        f"Datos del invitado: {g.person()}, con domicilio en {g.city()}.",
        "Materia: pensión de alimentos, régimen de visitas y tenencia.",
        f"Pretensión: fijar una pensión de alimentos mensual de {g.amount()} a favor del menor.",
        "Solicito al centro de conciliación invitar a la otra parte a la audiencia para llegar a un acuerdo.",
        g.opt("Declaro bajo juramento que no he iniciado proceso judicial sobre la misma materia."),
    ]


def conc_empresa(g: Gen) -> list[str]:
    return [
        f"Sumilla: Solicitamos invitación a conciliar a {g.company()}",
        f"{g.company()}, debidamente representada por {g.person()}, solicita al centro de conciliación cursar invitación a conciliar.",
        f"Materia conciliable: indemnización por daños y perjuicios por {g.amount()} derivada del incumplimiento contractual.",
        "Descripción de la controversia: la parte invitada no entregó los bienes en el plazo pactado.",
        "Pretensión: que se acuerde el pago de la indemnización en un cronograma de cuotas.",
        "Se adjunta la vigencia de poder del representante y la copia del contrato.",
        g.opt("Requerimos que la audiencia de conciliación se realice de manera virtual."),
    ]


# ---------------------------------------------------------------------------- acta
def acta_instalacion(g: Gen) -> list[str]:
    return [
        g.pick(["ACTA DE INSTALACIÓN DEL TRIBUNAL ARBITRAL", "ACTA DE AUDIENCIA DE INSTALACIÓN"]),
        f"Expediente N.° {g.case()}",
        f"En la ciudad de {g.city()}, siendo las {g.r.randint(8, 17)}:00 horas del {g.date()}, se reunieron los miembros del tribunal arbitral.",
        f"Presidente: {g.person()}. Árbitros: {g.person()} y {g.person()}.",
        f"Asistieron por la parte demandante {g.person()} y por la parte demandada {g.person()}.",
        "Los árbitros ratificaron su aceptación y declararon no tener impedimento alguno.",
        "Se fijaron las reglas del proceso y los honorarios arbitrales.",
        "No habiendo más asuntos que tratar, se levantó la sesión, firmando los presentes en señal de conformidad.",
    ]


def acta_conciliacion_acuerdo(g: Gen) -> list[str]:
    return [
        g.pick(["ACTA DE CONCILIACIÓN CON ACUERDO TOTAL", "ACTA DE CONCILIACIÓN N.° " + str(g.r.randint(10, 999))]),
        f"En {g.city()}, a los {g.date()}, ante el conciliador extrajudicial {g.person()}, se presentaron las partes.",
        f"Solicitante: {g.party()}. Invitado: {g.party()}.",
        "Hechos expuestos en la solicitud: se reproducen los hechos descritos en la solicitud de conciliación.",
        f"ACUERDO CONCILIATORIO: el invitado se compromete a pagar {g.amount()} en {g.r.randint(2, 10)} cuotas mensuales.",
        "Verificación de los acuerdos adoptados: el abogado del centro verificó la legalidad de los acuerdos.",
        "Leída el acta, los intervinientes la firman en señal de conformidad; constituye título de ejecución.",
    ]


def acta_inasistencia(g: Gen) -> list[str]:
    return [
        "ACTA DE CONCILIACIÓN POR INASISTENCIA DE UNA DE LAS PARTES",
        f"Expediente N.° {g.case()}",
        f"Siendo las {g.r.randint(9, 18)}:30 horas del {g.date()}, se dejó constancia de la asistencia del solicitante {g.person()}.",
        f"Se deja constancia de la inasistencia del invitado {g.party()}, pese a haber sido debidamente notificado.",
        "No habiéndose podido realizar la audiencia, se da por concluido el procedimiento conciliatorio.",
        "Se expide la presente acta para los fines de ley.",
    ]


def acta_sesion(g: Gen) -> list[str]:
    return [
        g.pick(["ACTA DE SESIÓN DE DIRECTORIO", "ACTA DE JUNTA GENERAL DE ACCIONISTAS", "ACTA DE REUNIÓN DE COMITÉ"]),
        f"En {g.city()}, el {g.date()}, se reunieron los miembros bajo la presidencia de {g.person()}.",
        f"Quórum: asistieron {g.r.randint(3, 12)} miembros, verificándose el quórum reglamentario.",
        "Agenda: 1. Aprobación del acta anterior. 2. Informe de gestión. 3. Aprobación del presupuesto.",
        f"Acuerdos: se aprobó por unanimidad el presupuesto de {g.amount()} para el siguiente periodo.",
        "No habiendo otro punto que tratar, se levantó la sesión y se procedió a la firma del acta.",
    ]


# ---------------------------------------------------------------------- resolución
def res_procesal(g: Gen) -> list[str]:
    return [
        f"RESOLUCIÓN N.° {g.r.randint(1, 40)}",
        f"Expediente: {g.case()}",
        f"{g.city()}, {g.date()}",
        f"VISTOS: el escrito presentado por {g.party()}; y,",
        "CONSIDERANDO: Que, conforme a las reglas del proceso, corresponde pronunciarse sobre la admisión de los medios probatorios ofrecidos.",
        "Que, el tribunal arbitral ha evaluado los argumentos de ambas partes.",
        "SE RESUELVE: PRIMERO: Admitir los medios probatorios ofrecidos. SEGUNDO: Citar a las partes a la audiencia de pruebas.",
        "Notifíquese a las partes.",
    ]


def res_laudo(g: Gen) -> list[str]:
    return [
        "LAUDO ARBITRAL DE DERECHO",
        f"Demandante: {g.company()}. Demandada: {g.company()}.",
        f"Tribunal arbitral: {g.person()} (presidente), {g.person()} y {g.person()}.",
        "I. ANTECEDENTES. II. POSICIÓN DE LAS PARTES. III. ANÁLISIS DE LOS PUNTOS CONTROVERTIDOS.",
        "El tribunal considera que se encuentra acreditado el incumplimiento de las obligaciones contractuales.",
        f"DECISIÓN: El tribunal arbitral, por unanimidad, LAUDA: declarar FUNDADA la demanda y ordenar el pago de {g.amount()}.",
        "Disponer que cada parte asuma los costos arbitrales en partes iguales.",
    ]


def res_administrativa(g: Gen) -> list[str]:
    return [
        g.pick(["RESOLUCIÓN GERENCIAL", "RESOLUCIÓN DIRECTORAL", "RESOLUCIÓN DE SECRETARÍA GENERAL"]) + f" N.° {g.r.randint(1, 500)}-{g.r.randint(2021, 2026)}",
        f"{g.city()}, {g.date()}",
        "VISTO: el informe técnico de la oficina correspondiente; y",
        "CONSIDERANDO: Que, de conformidad con las facultades conferidas por el reglamento de organización y funciones;",
        "Que, resulta necesario aprobar la directiva propuesta para la mejora de los procedimientos internos;",
        "SE RESUELVE: Artículo 1.- APROBAR la directiva. Artículo 2.- ENCARGAR su cumplimiento a las áreas competentes.",
        "Regístrese, comuníquese y archívese.",
    ]


def res_recusacion(g: Gen) -> list[str]:
    return [
        "RESOLUCIÓN QUE RESUELVE RECUSACIÓN",
        f"Expediente N.° {g.case()}",
        f"VISTA la recusación formulada por {g.party()} contra el árbitro {g.person()}.",
        "CONSIDERANDO: que la recusación se sustenta en la existencia de dudas justificadas sobre la imparcialidad del árbitro.",
        "Que, del análisis de los descargos, no se aprecian circunstancias que afecten la independencia del árbitro.",
        "SE RESUELVE: Declarar INFUNDADA la recusación. Notifíquese a las partes y al árbitro recusado.",
    ]


# ------------------------------------------------------------------------- informe
def inf_pericial(g: Gen) -> list[str]:
    return [
        g.pick(["INFORME PERICIAL", "INFORME PERICIAL CONTABLE", "DICTAMEN PERICIAL DE INGENIERÍA"]),
        f"Perito: {g.person()}. Expediente: {g.case()}.",
        "1. OBJETO DE LA PERICIA: determinar el monto de los daños alegados por la parte demandante.",
        "2. METODOLOGÍA: se revisaron los estados financieros, comprobantes de pago y valorizaciones de obra.",
        f"3. ANÁLISIS: se identificaron desviaciones respecto del presupuesto por {g.amount()}.",
        "4. CONCLUSIONES: el perito concluye que el monto reclamado se encuentra parcialmente sustentado.",
        "5. RECOMENDACIONES: verificar la documentación complementaria antes de la audiencia.",
    ]


def inf_gestion(g: Gen) -> list[str]:
    return [
        f"INFORME DE GESTIÓN {g.pick(['MENSUAL', 'TRIMESTRAL', 'ANUAL'])}",
        f"Área: {g.pick(['Secretaría Arbitral', 'Tecnología y Transformación Digital', 'Administración', 'Centro de Conciliación'])}",
        f"Periodo: {g.pick(MONTHS)} de {g.r.randint(2021, 2026)}.",
        f"Resumen: durante el periodo se atendieron {g.r.randint(20, 400)} expedientes y se concluyeron {g.r.randint(5, 120)}.",
        "Indicadores: el tiempo promedio de atención se redujo respecto del periodo anterior.",
        "Dificultades: se identificaron demoras en la digitalización de documentos físicos.",
        "Conclusiones y recomendaciones: continuar con la automatización de los procesos documentales.",
    ]


def inf_tecnico(g: Gen) -> list[str]:
    return [
        f"INFORME TÉCNICO N.° {g.r.randint(1, 300)}-{g.r.randint(2021, 2026)}",
        f"A: {g.person()}. De: {g.person()}. Fecha: {g.date()}.",
        "Asunto: evaluación técnica de la propuesta presentada.",
        "I. ANTECEDENTES. II. ANÁLISIS TÉCNICO. III. CONCLUSIONES.",
        f"Se evaluaron las especificaciones técnicas y el presupuesto referencial de {g.amount()}.",
        "Se concluye que la propuesta cumple con los requisitos mínimos establecidos.",
        "Se recomienda continuar con el trámite correspondiente.",
    ]


def inf_legal(g: Gen) -> list[str]:
    return [
        g.pick(["INFORME LEGAL", "OPINIÓN LEGAL", "INFORME JURÍDICO"]) + f" N.° {g.r.randint(1, 200)}",
        f"Dirigido a: {g.person()}. Elaborado por: {g.person()}, abogado.",
        "Materia: viabilidad de iniciar acciones frente al incumplimiento contractual.",
        "ANÁLISIS: de la revisión del contrato se advierte la existencia de un convenio arbitral y de una cláusula de penalidades.",
        "Se evaluó la conveniencia de acudir previamente a conciliación antes del arbitraje.",
        "CONCLUSIÓN: es jurídicamente viable iniciar el procedimiento correspondiente.",
    ]


# ------------------------------------------------------------- administrativo
def adm_oficio(g: Gen) -> list[str]:
    return [
        f"OFICIO N.° {g.r.randint(1, 900)}-{g.r.randint(2021, 2026)}",
        f"{g.city()}, {g.date()}",
        f"Señor(a): {g.person()}",
        "Asunto: Remisión de información solicitada",
        "Tengo el agrado de dirigirme a usted para saludarlo cordialmente y, a la vez, remitirle la información solicitada mediante el documento de la referencia.",
        "Hago propicia la ocasión para expresarle las muestras de mi especial consideración.",
        "Atentamente,",
    ]


def adm_memorando(g: Gen) -> list[str]:
    return [
        f"MEMORANDO N.° {g.r.randint(1, 900)}",
        f"Para: {g.person()}. De: {g.pick(['Gerencia General', 'Recursos Humanos', 'Oficina de Administración', 'Logística'])}.",
        f"Asunto: {g.pick(['Programación de vacaciones', 'Uso del sistema de trámite documentario', 'Horario de atención', 'Entrega de equipos'])}",
        "Por medio del presente se comunica que, a partir de la fecha, deberá cumplir con las disposiciones indicadas.",
        "Se solicita dar cumplimiento a lo dispuesto y comunicar al personal a su cargo.",
    ]


def adm_constancia(g: Gen) -> list[str]:
    return [
        g.pick(["CONSTANCIA DE TRABAJO", "CERTIFICADO DE TRABAJO", "CONSTANCIA DE PRESTACIÓN DE SERVICIOS"]),
        f"La Oficina de Recursos Humanos de {g.company()} hace constar que:",
        f"{g.person()}, identificado con DNI N.° {g.dni()}, labora en la institución desde el {g.date()}, desempeñando el cargo de "
        f"{g.pick(['asistente administrativo', 'analista', 'secretario', 'practicante', 'coordinador'])}.",
        "Se expide la presente a solicitud del interesado para los fines que estime convenientes.",
    ]


def adm_carta(g: Gen) -> list[str]:
    return [
        f"CARTA N.° {g.r.randint(1, 500)}-{g.r.randint(2021, 2026)}",
        f"Señores {g.company()}",
        f"Referencia: {g.pick(['solicitud de cotización', 'renovación de servicio', 'pago de factura pendiente', 'actualización de datos'])}",
        "Por medio de la presente nos dirigimos a ustedes para solicitarles la atención del asunto de la referencia.",
        f"Agradeceremos remitir la información al correo {g.mail()}.",
        "Sin otro particular, nos despedimos.",
    ]


# ----------------------------------------------------------------------- otros
def otro_cv(g: Gen) -> list[str]:
    return [
        "CURRÍCULUM VITAE",
        g.person(),
        f"Correo: {g.mail()}. Ciudad: {g.city()}.",
        "Perfil profesional: estudiante de ingeniería con interés en desarrollo de software y análisis de datos.",
        f"Experiencia: practicante en {g.company()} ({g.r.randint(2021, 2026)}).",
        "Habilidades: Python, SQL, trabajo en equipo, comunicación efectiva.",
        "Idiomas: inglés intermedio.",
    ]


def otro_boletin(g: Gen) -> list[str]:
    return [
        g.pick(["BOLETÍN INFORMATIVO", "NOTA DE PRENSA", "NEWSLETTER"]),
        f"Edición de {g.pick(MONTHS)}",
        f"Este mes celebramos el aniversario institucional con una ceremonia en {g.city()}.",
        "Además, presentamos las actividades culturales y deportivas programadas para el personal.",
        "No te pierdas nuestra sección de recomendaciones de lectura y bienestar.",
    ]


def otro_invitacion(g: Gen) -> list[str]:
    return [
        g.pick(["INVITACIÓN", "PROGRAMA DEL SEMINARIO", "DIPLOMADO"]),
        f"Te invitamos al {g.pick(['seminario', 'webinar', 'curso', 'congreso'])} sobre "
        f"{g.pick(['transformación digital', 'inteligencia artificial', 'gestión pública', 'liderazgo'])}.",
        f"Fecha: {g.date()}. Lugar: auditorio principal, {g.city()}.",
        f"Ponentes: {g.person()} y {g.person()}.",
        "Inscripciones abiertas. Cupos limitados. Se entregará certificado de participación.",
    ]


def otro_manual(g: Gen) -> list[str]:
    return [
        g.pick(["MANUAL DE USUARIO", "GUÍA RÁPIDA DE USO", "INSTRUCTIVO"]),
        f"Sistema: {g.pick(['plataforma de mesa de partes virtual', 'aplicación móvil', 'portal de pagos en línea'])}",
        "1. Ingrese a la plataforma con su usuario y contraseña.",
        "2. Seleccione la opción deseada en el menú principal.",
        "3. Complete el formulario y presione el botón Enviar.",
        "Requisitos del sistema: navegador actualizado y conexión a internet.",
        "Preguntas frecuentes: si olvidó su contraseña, utilice la opción de recuperación.",
    ]


TEMPLATES: dict[str, list[Callable[[Gen], list[str]]]] = {
    "contrato": [contrato_locacion, contrato_arrendamiento, contrato_compraventa, contrato_obra],
    "solicitud_arbitraje": [arb_peticion, arb_designacion, arb_emergencia, arb_carta],
    "solicitud_conciliacion": [conc_dinero, conc_desalojo, conc_alimentos, conc_empresa],
    "acta": [acta_instalacion, acta_conciliacion_acuerdo, acta_inasistencia, acta_sesion],
    "resolucion": [res_procesal, res_laudo, res_administrativa, res_recusacion],
    "informe": [inf_pericial, inf_gestion, inf_tecnico, inf_legal],
    "administrativo": [adm_oficio, adm_memorando, adm_constancia, adm_carta],
    "otros": [otro_cv, otro_boletin, otro_invitacion, otro_manual],
}


def render(g: Gen, template: Callable[[Gen], list[str]]) -> str:
    """Build one document: template sections + shared boilerplate + light degradation."""
    lines = [line for line in template(g) if line]
    # Real documents are often partial (first pages only) or carry boilerplate.
    if g.r.random() < 0.25 and len(lines) > 4:
        lines = lines[: g.r.randint(3, len(lines) - 1)]
    for line in g.noise(g.r.randint(0, 3)):
        lines.insert(g.r.randint(0, len(lines)), line)
    text = "\n".join(lines)
    if g.r.random() < 0.15:  # OCR-like character drops
        text = "".join(ch for ch in text if g.r.random() > 0.03)
    return text


def generate(per_template: int, seed: int) -> list[dict[str, str]]:
    g = Gen(seed)
    rows = []
    for label, templates in TEMPLATES.items():
        for t_index, template in enumerate(templates):
            for _ in range(per_template):
                rows.append({
                    "id": str(len(rows) + 1),
                    "label": label,
                    "template": f"{label}:{t_index}",
                    "text": render(g, template),
                })
    g.r.shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-template", type=int, default=60)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    rows = generate(args.per_template, args.seed)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["id", "label", "template", "text"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} synthetic documents written to {OUT}")


if __name__ == "__main__":
    main()
