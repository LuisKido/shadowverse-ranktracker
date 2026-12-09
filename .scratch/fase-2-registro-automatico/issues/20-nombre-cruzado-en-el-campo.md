# 20 — Nombre cruzado en el campo: el Titiritero salió como Eudie

**What to build:** Que el campo no le pase a un Seguidor nuevo el nombre de otro. En tu T8 de la Partida #34, el Titiritero Enamorado (2/2) apareció como "Eudie, Doncella Renacida 2/2".

**Blocked by:** —

**Status:** needs-triage

## Lo que se sabe (salida de `live`)

```
04:56   Eudie, Doncella Renacida
[campo 05:00] Tú: ? 3/3
05:00   Titiritero Enamorado
[campo] Tú: Eudie, Doncella Renacida
[campo 05:05] Tú: ? 3/3 · Eudie, Doncella Renacida 2/2 · ? 1/1
[campo 05:14] Tú: Eudie, Doncella Renacida 5/5 · Eudie, Doncella Renacida 2/2 · ? 1/1
```

- El nombre de Eudie (3/3) llegó en segundo plano. Para entonces, el seguimiento de posiciones (`FieldWatcher._follow` y `_cost`) ya había corrido los lugares: el nombre quedó en el lugar del Titiritero.
- Luis confirmó que el 2/2 era el Titiritero.

## Ideas

- Al llegar un nombre, comprobar que el ataque y la defensa del lugar sigan cuadrando con el catálogo (Eudie 3/3, Titiritero 2/2). Si no cuadran, descartarlo o volver a identificar.
- Asociar el nombre al Seguidor por su identidad de seguimiento, no a la posición en la lista.

En general, tus Seguidores casi nunca tienen nombre ("? 2/1"), y el campo parpadea a "—" durante las animaciones. Eso queda para el ticket 12.
