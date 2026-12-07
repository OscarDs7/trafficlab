from simulador import InterseccionSimulada 

interseccion_a = InterseccionSimulada(desfase=0)
interseccion_b = InterseccionSimulada(desfase=12)

for segundo in [0, 8, 11, 13, 25, 45]:
    estado_a = interseccion_a.estado_en(segundo)
    estado_b = interseccion_b.estado_en(segundo)

    print(f"\nTiempo global: {segundo} s")

    print(
        f"A: fase={estado_a.fase}, "
        f"etapa={estado_a.etapa}, "
        f"NS={estado_a.norte_sur}, "
        f"EO={estado_a.este_oeste}"
    )

    print(
        f"B: fase={estado_b.fase}, "
        f"etapa={estado_b.etapa}, "
        f"NS={estado_b.norte_sur}, "
        f"EO={estado_b.este_oeste}"
    )