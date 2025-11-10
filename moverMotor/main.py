from gpiozero import Servo
from time import sleep

# O pino físico 32 corresponde ao pino GPIO 12 (BCM).
# O pino deve ser referenciado pelo seu número GPIO, que é 12.
PINO_SERVO = 12 
PINO_SERVO_2 = 13 

# Configurações do Servo:
# O MG996R é um servo motor do tipo TowerPro/HS-322.
# É crucial configurar os valores de pulso para garantir 0° e 180°.
# Por padrão (gpiozero), 1ms é -1 (0°) e 2ms é +1 (180°), mas servos grandes como o MG996R
# geralmente precisam de uma faixa maior de pulso (0.5ms a 2.5ms).
#
# min_pulse_width (0.5ms) = 0 graus
# max_pulse_width (2.5ms) = 180 graus
servo = Servo(
    PINO_SERVO,
    min_pulse_width=0.5/1000,  # 0.5 milissegundos
    max_pulse_width=2.5/1000   # 2.5 milissegundos
)

servo2 = Servo(
    PINO_SERVO_2,
    min_pulse_width=0.5/1000,  # 0.5 milissegundos
    max_pulse_width=2.5/1000   # 2.5 milissegundos
)

def setar_angulo(angulo_graus):
    """
    Mapeia um ângulo de 0 a 180 graus para a faixa de valor (-1 a 1) do gpiozero.
    -1.0 equivale a min_pulse_width (0 graus)
    +1.0 equivale a max_pulse_width (180 graus)
    """
    # A faixa de valores do gpiozero é de 2 (de -1 a +1).
    # O mapeamento é: (ângulo / 90) - 1
    valor_gpiozero = (angulo_graus / 90) - 1
    
    # Aplica o valor, garantindo que esteja no limite aceitável de -1 a 1
    servo.value = max(-1.0, min(1.0, valor_gpiozero))
    servo2.value = max(-1.0, min(1.0, valor_gpiozero))
    print(f"Movendo para {angulo_graus} graus (Valor: {servo.value:.2f})")
    print(f"Movendo para {angulo_graus} graus (Valor: {servo2.value:.2f})")

try:
    print("Iniciando controle do servo. Pressione Ctrl+C para sair.")
    
    # Move para a posição inicial
    setar_angulo(0)
    sleep(1) 

    # Movimento de teste: 0 -> 90 -> 180 -> 90 -> 0
    while True:
        setar_angulo(180)
        sleep(2)
        
        setar_angulo(90)
        sleep(2)
        
        setar_angulo(0)
        sleep(2)

except KeyboardInterrupt:
    print("\nPrograma encerrado pelo usuário.")
    
finally:
    # Desliga o sinal PWM do servo
    servo.close()
    servo2.close()
    print("Recursos GPIO liberados.")