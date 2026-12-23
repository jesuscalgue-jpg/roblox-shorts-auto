def crear_brujula_lunar(coleccion, nombre="brujula_lunar"):
    from assets.generador_modelos import construir_modelo
    return construir_modelo(coleccion, nombre, 0.15, [('cilindro', (0, 0, 0.02), (0.15, 0.15, 0.04), '#0000FF', (0, 0, 0)), ('caja', (0, 0, 0.06), (0.1, 0.02, 0.04), '#FFFFFF', (0, 0, 45)), ('caja', (0, 0, 0.06), (0.1, 0.02, 0.04), '#FFFFFF', (0, 0, 135)), ('esfera', (0, 0, 0.09), (0.03, 0.03, 0.03), '#FFFF00', (0, 0, 0))])
