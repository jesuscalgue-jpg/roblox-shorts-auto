def crear_engranaje_roto(coleccion, nombre="engranaje_roto"):
    from assets.generador_modelos import construir_modelo
    return construir_modelo(coleccion, nombre, 0.1, [('cilindro', (0, 0, 0.025), (0.1, 0.1, 0.05), '#AAAAAA', (0, 0, 0)), ('caja', (0.04, 0, 0.025), (0.04, 0.02, 0.05), '#AAAAAA', (0, 0, 0)), ('caja', (-0.03, 0.03, 0.025), (0.03, 0.02, 0.05), '#AAAAAA', (0, 0, 45)), ('caja', (-0.03, -0.03, 0.025), (0.03, 0.02, 0.05), '#AAAAAA', (0, 0, -45)), ('caja', (0, 0, 0.025), (0.02, 0.02, 0.05), '#888888', (0, 0, 0))])
