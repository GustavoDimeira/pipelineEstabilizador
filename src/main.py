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

piston_fl = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_fl')
piston_fr = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_fr')
piston_bl = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_bl')
piston_br = ctrl.Consequent(np.arange(-100, 101, 1), 'piston_br')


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
for piston in [piston_fl, piston_fr, piston_bl, piston_br]:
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

# Definindo as ações para os pistões de forma reutilizável
# Ação(pistão1, pistão2, pistão3, pistão4)
A_12_S_34_D = (piston_fl[subir], piston_fr[subir], piston_bl[descer], piston_br[descer])
A_34_S_12_D = (piston_fl[descer], piston_fr[descer], piston_bl[subir], piston_br[subir])
A_24_S_13_D = (piston_fl[descer], piston_fr[subir], piston_bl[descer], piston_br[subir])
A_13_S_24_D = (piston_fl[subir], piston_fr[descer], piston_bl[subir], piston_br[descer])

A_124_S_3_D = (piston_fl[subir], piston_fr[subir], piston_bl[descer], piston_br[subir])
A_123_S_4_D = (piston_fl[subir], piston_fr[subir], piston_bl[subir], piston_br[descer])
A_342_S_1_D = (piston_fl[descer], piston_fr[subir], piston_bl[subir], piston_br[subir])
A_341_S_2_D = (piston_fl[subir], piston_fr[descer], piston_bl[subir], piston_br[subir])

# Categoria 1: Um eixo (longe da posição)
rules_cat1 = [
    ctrl.Rule(pitch['Muito_Pos'], A_12_S_34_D),
    ctrl.Rule(pitch['Muito_Neg'], A_34_S_12_D),
    ctrl.Rule(roll['Muito_Pos'], A_24_S_13_D),
    ctrl.Rule(roll['Muito_Neg'], A_13_S_24_D),
]

# Categoria 2: Dois eixos (longe da posição)
rules_cat2 = [
    ctrl.Rule(pitch['Muito_Pos'] & roll['Muito_Pos'], A_124_S_3_D),
    ctrl.Rule(pitch['Muito_Pos'] & roll['Muito_Neg'], A_123_S_4_D),
    ctrl.Rule(pitch['Muito_Neg'] & roll['Muito_Pos'], A_342_S_1_D),
    ctrl.Rule(pitch['Muito_Neg'] & roll['Muito_Neg'], A_341_S_2_D),
]

# Categoria 3: Um eixo (próximo da posição)
rules_cat3 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'], A_12_S_34_D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'], A_34_S_12_D),
    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Pos'], A_24_S_13_D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Neg'], A_13_S_24_D),
]

# Categoria 4: Dois eixos (próximo da posição)
rules_cat4 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Pouco_Pos'] & vel_rot_x['Pos'], A_124_S_3_D),
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Pouco_Neg'] & vel_rot_x['Neg'], A_123_S_4_D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Pouco_Pos'] & vel_rot_x['Pos'], A_342_S_1_D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Pouco_Neg'] & vel_rot_x['Neg'], A_341_S_2_D),
]

# Categoria 5: Dois eixos (misto - próximo e longe)
rules_cat5 = [
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Muito_Pos'], A_124_S_3_D),
    ctrl.Rule(pitch['Pouco_Pos'] & vel_rot_y['Pos'] & roll['Muito_Neg'], A_123_S_4_D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Muito_Pos'], A_342_S_1_D),
    ctrl.Rule(pitch['Pouco_Neg'] & vel_rot_y['Neg'] & roll['Muito_Neg'], A_341_S_2_D),

    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Pos'] & pitch['Muito_Pos'], A_124_S_3_D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Neg'] & pitch['Muito_Pos'], A_123_S_4_D),
    ctrl.Rule(roll['Pouco_Pos'] & vel_rot_x['Pos'] & pitch['Muito_Neg'], A_342_S_1_D),
    ctrl.Rule(roll['Pouco_Neg'] & vel_rot_x['Neg'] & pitch['Muito_Neg'], A_341_S_2_D),
]

# Ação para a Zona Morta - Todos os pistões devem "manter" a posição (ação zero/próximo de zero)
A_MANTER = (piston_fl['manter'], piston_fr['manter'], piston_bl['manter'], piston_br['manter'])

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
    if (value > 45): return "⇑"
    if (value < -45): return "⇓"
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

            fl = output.get('piston_fl', 0.0)
            fr = output.get('piston_fr', 0.0)
            bl = output.get('piston_bl', 0.0)
            br = output.get('piston_br', 0.0)

            limpar_k_linhas(4)
            print(f"Entradas: Pitch={sensor_data['pitch']:>5.1f}°, Roll={sensor_data['roll']:>5.1f}°, VelY={sensor_data['ace_roll']:>5.1f}°/s, VelX={sensor_data['ace_pitch']:>5.1f}°/s")
            print(f"Saídas (Ação): FL={fl:>6.2f} | FR={fr:>6.2f} | BL={bl:>6.2f} | BR={br:>6.2f}")
            print(f"Frente_Esquerda: {get_action(fl)} | Frente_Direita: {get_action(fr)}")
            print(f"Atras_Esquerda:  {get_action(bl)} | Atras_Direita:  {get_action(br)}")

            time.sleep(.1)

    except KeyboardInterrupt:
        print("\nSimulação encerrada.")