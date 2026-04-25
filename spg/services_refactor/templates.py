WORKOUT_PLAN_TEMPLATES = {
    "full_body_base": {
        "label": "Full body base",
        "description": "Tres sesiones simples para crear adherencia y técnica.",
        "content": """# Plan de entrenamiento: base full body

## Objetivo
- Consolidar técnica y constancia para {goal}

## Semana tipo
### Día 1
- Sentadilla goblet: 4x8
- Press banca o flexiones: 4x8
- Remo con mancuerna: 3x10
- Plancha frontal: 3x30 s

### Día 2
- Peso muerto rumano: 4x8
- Press militar: 3x10
- Jalón al pecho o dominadas asistidas: 3x10
- Paseo del granjero: 3x20 m

### Día 3
- Zancadas: 3x10 por pierna
- Press inclinado: 3x10
- Remo sentado: 3x12
- Core anti-rotación: 3x12

## Indicaciones
- Descanso entre series: 60-90 s
- Mantener 1-2 repeticiones en reserva
- Registrar sensaciones al final de cada sesión
""",
    },
    "fat_loss_circuit": {
        "label": "Pérdida de grasa",
        "description": "Fuerza + densidad de trabajo para mejorar gasto energético.",
        "content": """# Plan de entrenamiento: pérdida de grasa

## Objetivo
- Mejorar composición corporal y adherencia para {goal}

## Bloque principal
### Día A
- Sentadilla: 4x10
- Press horizontal: 4x10
- Remo: 4x10
- Finisher: 8 minutos EMOM de burpees suaves y remo

### Día B
- Peso muerto rumano: 4x8
- Press militar: 3x10
- Zancadas caminando: 3x12 por pierna
- Finisher: bicicleta 12 minutos zona media

### Día C
- Circuito x 4 vueltas:
  - Step-up: 12 por pierna
  - Flexiones: 10-15
  - Jalón: 12
  - Plancha: 35 s

## Indicaciones
- Priorizar técnica sobre velocidad
- Caminar 7.000-10.000 pasos al día
- Revisar recuperación cada semana
""",
    },
    "strength_focus": {
        "label": "Fuerza estructurada",
        "description": "Base de fuerza con progresión clara en básicos.",
        "content": """# Plan de entrenamiento: fuerza estructurada

## Objetivo
- Prioridad principal: {goal}

## Día 1
- Sentadilla: 5x5
- Press banca: 5x5
- Remo con barra: 4x6
- Curl femoral: 3x10

## Día 2
- Peso muerto: 5x3
- Press militar: 5x5
- Dominadas asistidas: 4x6
- Core: rueda abdominal 3x8

## Día 3
- Sentadilla frontal: 4x6
- Press inclinado: 4x6
- Hip thrust: 4x8
- Face pull: 3x15

## Indicaciones
- Progresar 2-2.5 kg cuando se completen todas las series
- RPE objetivo: 7-8
- Registrar carga y repeticiones en cada sesión
""",
    },
}

NUTRITION_PLAN_TEMPLATES = {
    "recomposition": {
        "label": "Recomposición",
        "description": "Estructura equilibrada para mejorar masa magra y control de grasa.",
        "content": """# Plan nutricional: recomposición

## Objetivo
- Dar soporte a {goal}

## Base diaria
- Proteína: 1.8-2.2 g/kg
- Verduras en comida y cena
- Agua: 30-35 ml/kg
- Repartir hidratos alrededor del entrenamiento

## Estructura sugerida
- Desayuno: proteína + fruta + carbohidrato simple
- Comida: proteína magra + arroz/patata + verdura
- Merienda: yogur alto en proteína + fruta
- Cena: proteína + verduras + grasa de calidad

## Seguimiento
- Registrar al menos 5 días por semana
- Ajustar calorías según energía, hambre y progreso
""",
    },
    "performance": {
        "label": "Rendimiento",
        "description": "Más foco en energía pre y post entreno.",
        "content": """# Plan nutricional: rendimiento

## Objetivo
- Mantener energía y recuperación para {goal}

## Prioridades
- Carbohidratos suficientes en días de carga alta
- Proteína repartida en 4 ingestas
- Sodio e hidratación revisados en sesiones largas

## Estructura sugerida
- Pre-entreno 60-90 min: carbohidrato fácil + proteína ligera
- Post-entreno: proteína 25-35 g + carbohidrato
- Cena: proteína completa + vegetales + carbohidrato complejo

## Seguimiento
- Registrar sensaciones de energía, digestión y saciedad
- Ajustar la cena previa a entrenos exigentes
""",
    },
    "deficit_soft": {
        "label": "Déficit suave",
        "description": "Reducción calórica moderada para sostener adherencia.",
        "content": """# Plan nutricional: déficit suave

## Objetivo
- Reducir grasa manteniendo rendimiento para {goal}

## Base diaria
- Déficit estimado: 250-400 kcal
- Proteína: 2 g/kg
- Priorizar alimentos saciantes y poco procesados
- 2-3 frutas al día

## Estructura sugerida
- Plato principal: mitad verduras, cuarto proteína, cuarto carbohidrato
- Snack: proteína + fruta o frutos secos controlados
- Cena ligera con proteína alta y verduras

## Seguimiento
- Registrar hambre, adherencia y peso semanal
- Evitar recortes agresivos si baja el rendimiento
""",
    },
}


def _get_template_source(plan_type):
    if plan_type == "workout":
        return WORKOUT_PLAN_TEMPLATES
    if plan_type == "nutrition":
        return NUTRITION_PLAN_TEMPLATES
    return None


def get_plan_templates(plan_type):
    source = _get_template_source(plan_type)
    if source is None:
        return []
    return [
        {"id": template_id, "label": template["label"], "description": template["description"]}
        for template_id, template in source.items()
    ]


def get_plan_template_content(plan_type, template_id, *, goal=None):
    source = _get_template_source(plan_type)
    if source is None:
        return None
    template = source.get(template_id)
    if not template:
        return None
    return template["content"].format(goal=goal or "el objetivo actual del cliente")
