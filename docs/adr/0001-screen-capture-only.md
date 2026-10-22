# Automatización solo por captura de pantalla, nunca memoria ni red

Para automatizar el registro (Fase 2), la app solo observa la ventana del juego: captura la pantalla y aplica visión por computadora. Nunca lee la memoria del proceso, no inyecta código, no intercepta tráfico de red y no llama a APIs internas del cliente. Los Términos de Servicio de Shadowverse: Worlds Beyond prohíben la ingeniería inversa, "obtener datos de los servidores y sistemas de red" y las herramientas externas que afecten el servicio, y lo que está en juego es la cuenta del jugador. La consecuencia es aceptar menos datos y menor precisión: solo se puede registrar lo que se ve en pantalla.

## Considered Options

- **Lectura de memoria o captura de paquetes**: daría datos exactos y completos, incluida la mano y el mazo del Rival, pero viola el ToS y expone la cuenta a un ban. Rechazada.
- **Captura de pantalla**: es pasiva y no toca el proceso. El ToS no la menciona explícitamente; que sea aceptable es nuestra interpretación, no una garantía oficial.
