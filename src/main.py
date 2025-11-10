import numpy as np
from mpu6050_getData import get_data, inicialization
import skfuzzy as fuzz
from skfuzzy import control as ctrl
import time, sys
import itertools
import matplotlib.pyplot as plt


# --- 1. Definição das Variáveis Fuzzy ---
pitch = ctrl.Antecedent(np.arange(-60, 61, 1), 'pitch')
roll = ctrl.Antecedent(np.arange(-60, 61, 1), 'roll')
vel_rot_y = ctrl.Antecedent(np.arange(-250, 251, 1), 'ace_pitch')
vel_rot_x = ctrl.Antecedent(np.arange(-250, 251, 1), 'ace_roll')

piston_f = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_f')
piston_l = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_l')
piston_r = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_r')
piston_b = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_b')


# --- 2. Definição dos Conjuntos Fuzzy (Membership Functions) ---

# Para PITCH e ROLL (Ângulo de -60 a 60)
# As MFs são personalizadas para criar a zona morta (zero) e saturação (Muito)
for p in [pitch, roll]:
    # Muito Negativa (Ação máxima saturada abaixo de -25)
    p['Muito_Neg'] = fuzz.trapmf(p.universe, [-60, -60, -25, -15])

    # Pouco Negativa (Transição mais suave até 0)
    p['Pouco_Neg'] = fuzz.trimf(p.universe, [-20, -10, 0])

    # Zero (Zona Morta mais ampla: ±10°)
    p['zero'] = fuzz.trimf(p.universe, [-10, 0, 10])

    # Pouco Positiva (Transição suave)
    p['Pouco_Pos'] = fuzz.trimf(p.universe, [0, 10, 20])

    # Muito Positiva (Ação máxima saturada acima de 25)
    p['Muito_Pos'] = fuzz.trapmf(p.universe, [15, 25, 60, 60])



# Para VELOCIDADES ANGULARES Y e X (Ângulo/s de -250 a 250)
# Adicionado o conjunto 'zero' para identificar o estado de baixa velocidade.

# Velocidade Angular Y (Pitch Rate)
vel_rot_y['Neg'] = fuzz.trapmf(vel_rot_y.universe, [-250, -250, -50, 0])
vel_rot_y['Pos'] = fuzz.trapmf(vel_rot_y.universe, [0, 50, 250, 250])
vel_rot_y['zero'] = fuzz.trimf(vel_rot_y.universe, [-50, 0, 50])

# Velocidade Angular X (Roll Rate)
vel_rot_x['Neg'] = fuzz.trapmf(vel_rot_x.universe, [-250, -250, -50, 0])
vel_rot_x['Pos'] = fuzz.trapmf(vel_rot_x.universe, [0, 50, 250, 250])
vel_rot_x['zero'] = fuzz.trimf(vel_rot_x.universe, [-50, 0, 50])


# Para as SAÍDAS dos Pistões
for piston in [piston_f, piston_l, piston_r, piston_b]:
    # Ação de diminuir o comprimento
    piston['diminuir'] = fuzz.trimf(piston.universe, [-100, -100, 0])
    # Ação de manter/pouca correção
    piston['manter'] = fuzz.trimf(piston.universe, [-50, 0, 50])
    # Ação de aumentar o comprimento
    piston['aumentar'] = fuzz.trimf(piston.universe, [0, 100, 100])

# --- 3. Definição COMPLETA das Regras Fuzzy ---

# Mapeamento de "subir/descer" para "aumentar/diminuir"
subir = 'aumentar'
descer = 'diminuir'
manter = 'manter'

# Definindo as ações para os pistões de forma reutilizável
# Layout: 1=f, 2=l, 3=r, 4=b
# Ação(piston_f, piston_l, piston_r, piston_b)
A_1S_4D = (piston_f[subir], piston_l[manter], piston_r[manter], piston_b[descer])
A_4S_1D = (piston_f[descer], piston_l[manter], piston_r[manter], piston_b[subir])
A_3S_2D = (piston_f[manter], piston_l[descer], piston_r[subir], piston_b[manter])
A_2S_3D = (piston_f[manter], piston_l[subir], piston_r[descer], piston_b[manter])

A_13S_24D = (piston_f[subir], piston_l[descer], piston_r[subir], piston_b[descer])
A_12S_34D = (piston_f[subir], piston_l[subir], piston_r[descer], piston_b[descer])
A_34S_12D = (piston_f[descer], piston_l[descer], piston_r[subir], piston_b[subir])
A_24S_13D = (piston_f[descer], piston_l[subir], piston_r[descer], piston_b[subir])

# Categoria 1: Um eixo (longe da posição)
rules_cat1 = [
    ctrl.Rule(pitch['Muito_Pos'], A_1S_4D),
    ctrl.Rule(pitch['Muito_Neg'], A_4S_1D),
    ctrl.Rule(roll['Muito_Pos'], A_3S_2D),
    ctrl.Rule(roll['Muito_Neg'], A_2S_3D),
]

# Categoria 2: Dois eixos (longe da posição)
rules_cat2 = [
    ctrl.Rule(pitch['Muito_Pos'] & roll['Muito_Pos'], A_13S_24D),
    ctrl.Rule(pitch['Muito_Pos'] & roll['Muito_Neg'], A_12S_34D),
    ctrl.Rule(pitch['Muito_Neg'] & roll['Muito_Pos'], A_34S_12D),
    ctrl.Rule(pitch['Muito_Neg'] & roll['Muito_Neg'], A_24S_13D),
]

# Categoria 3: Um eixo (próximo da posição)
rules_cat3 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'], A_1S_4D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'], A_4S_1D),
    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Pos'], A_3S_2D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Neg'], A_2S_3D),
]

# Categoria 4: Dois eixos (próximo da posição)
rules_cat4 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Pouco_Pos'] & vel_rot_x['Pos'], A_13S_24D),
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Pouco_Neg'] & vel_rot_x['Neg'], A_12S_34D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Pouco_Pos'] & vel_rot_x['Pos'], A_34S_12D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Pouco_Neg'] & vel_rot_x['Neg'], A_24S_13D),
]

# Categoria 5: Dois eixos (misto - próximo e longe)
rules_cat5 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Muito_Pos'], A_13S_24D),
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Muito_Neg'], A_12S_34D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Muito_Pos'], A_34S_12D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Muito_Neg'], A_24S_13D),

    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Pos'] & pitch['Muito_Pos'], A_13S_24D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Pos'] & pitch['Muito_Pos'], A_12S_34D),
    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Neg'] & pitch['Muito_Neg'], A_34S_12D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Neg'] & pitch['Muito_Neg'], A_24S_13D),
]

# Ação para a Zona Morta - Todos os pistões devem "manter" a posição (ação zero/próximo de zero)
A_MANTER = (piston_f['manter'], piston_l['manter'], piston_r['manter'], piston_b['manter'])

# Categoria 6: Zona Morta (Dead Zone)
rules_cat6 = [
    # Se pitch e roll estão próximos de zero E as velocidades são baixas (ou zero)
    ctrl.Rule(pitch['zero'] & roll['zero'] & vel_rot_y['zero'] & vel_rot_x['zero'], A_MANTER)
]

# Juntando todas as regras (MUDAR ESTA LINHA)
all_rules = rules_cat1 + rules_cat2 + rules_cat3 + rules_cat4 + rules_cat5 + rules_cat6


# --- 4. Construção e Simulação do Sistema de Controle ---
stabilization_ctrl = ctrl.ControlSystem(all_rules)
stabilization_sim = ctrl.ControlSystemSimulation(stabilization_ctrl)

def limpar_k_linhas(k: int):
    sys.stdout.write(((
        '\033[1A'   # Sobe 1 linha
        '\033[2K'   # Apaga o conteúdo da linha
    ) * k))
    sys.stdout.flush()


def get_action(value):
    if (value > 15): return "⇑"
    if (value < -15): return "⇓"
    return "⇔"

# --- 5. Loop Principal de Execução ---
if __name__ == "__main__":
    print("Sistema de Controle Fuzzy")
    print("-----------------------------------")
    print("Gerando o 'canvas' das variáveis fuzzy...")

    print("\nIniciando Simulação do Controlador...")
    bias = inicialization(3)

    print("Leitura")
    try:
        while True:
            sensor_data = get_data(bias)
            stabilization_sim.inputs(sensor_data)
            stabilization_sim.compute()

            output = stabilization_sim.output

            f = output.get('piston_f', 0.0)
            l = output.get('piston_l', 0.0)
            r = output.get('piston_r', 0.0)
            b = output.get('piston_b', 0.0)

            limpar_k_linhas(4)
            print(f"Entradas: Pitch={sensor_data['pitch']:>5.1f}°, Roll={sensor_data['roll']:>5.1f}°, VelY={sensor_data['ace_roll']:>5.1f}°/s, VelX={sensor_data['ace_pitch']:>5.1f}°/s")
            print(f"Saídas (Ação): F={f:>6.2f} | L={l:>6.2f} | R={r:>6.2f} | B={b:>6.2f}")
            print(f"Frente: {get_action(f)} | Esquerda: {get_action(l)}")
            print(f"Direita: {get_action(r)} | Atras:  {get_action(b)}")

            time.sleep(.1)

    except KeyboardInterrupt:
        print("\nSimulação encerrada.")