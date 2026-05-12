# Procedimiento Baofeng UV-5R como respaldo SAT-ViRe

## Contexto normativo

La Resolucion 415 de 2010 del MINTIC regula bandas libres de licencia. Los equipos UV-5R deben programarse exclusivamente en canales permitidos, potencia minima necesaria y sin interferir servicios prioritarios.

## Programacion minima sugerida

| Canal | Uso sugerido | Notas |
|-------|--------------|-------|
| Canal comunitario A | Enlace lider-lider | Prueba de audio diaria 08:00 |
| Canal comunitario B | Enlace lider-centro logístico | Solo nivel >=3 |

Los tonos CTCSS deben acordarse con el comite tecnico para evitar apertura de squelch por ruido urbano.

## Prueba de enlace (QRV)

1. Bateria cargada, antena instalada.
2. Anunciar: *"Prueba SAT-ViRe, [indicativo], QRV"*.
3. Esperar confirmacion; registrar señal/nido.

## Contingencia por caida de datos moviles

1. El gateway deja de alimentar la nube: el nodo sigue almacenando localmente (cuando firmware lo habilite) y el lider cambia a radio.
2. El lider eleva por radio el mismo nivel de alerta validado en el ultimo panel autorizado.
3. Si hay discrepancia entre radio y ultimo SMS, prima la verificacion en terreno y se documenta la decision.

## Seguridad operacional

No transmitir datos personales completos ni coordenadas exactas de familias. Limitarse a rutas y puntos de encuentro publicos del Anexo E.
