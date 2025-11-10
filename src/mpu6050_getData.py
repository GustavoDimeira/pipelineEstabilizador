import time
import math
from mpu6050 import mpu6050

# Inicializa
mpu = mpu6050(0x68)

def get_pitch_roll(accel):
    ax, ay, az = accel['x'], accel['y'], accel['z']
    roll = math.atan2(ay, math.sqrt(ax*ax + az*az)) * 180.0 / math.pi
    pitch = math.atan2(-ax, math.sqrt(ay*ay + az*az)) * 180.0 / math.pi
    return pitch, roll


def calibrate_gyro(samples=500, delay=0.01):
    """Lê `samples` leituras com o sensor parado e retorna o bias (deg/s) para x,y,z."""
    print(f"Calibrando giroscópio: {samples} amostras — por favor mantenha o sensor imóvel...")
    sx = sy = sz = 0.0
    for i in range(samples):
        g = mpu.get_gyro_data()
        sx += g['x']
        sy += g['y']
        sz += g['z']
        time.sleep(delay)
    bias = {'x': sx / samples, 'y': sy / samples, 'z': sz / samples}
    print("Bias calculado:", bias)
    return bias


def loop_teste():
    # 1) Calibração inicial (execute com o módulo parado)
    bias = calibrate_gyro(samples=600, delay=0.01)  # ~6 segundos

    print("\nLeituras (corrigidas). Ctrl+C para parar.\n")
    try:
        prev_t = time.time()
        while True:
            accel = mpu.get_accel_data()  # em g
            gyro_raw = mpu.get_gyro_data()  # em deg/s

            gyro = {
                'x': gyro_raw['x'] - bias['x'],
                'y': gyro_raw['y'] - bias['y'],
                'z': gyro_raw['z'] - bias['z']
            }

            pitch, roll = get_pitch_roll(accel)

            print("---")
            print(f"Roll: {roll:7.2f}° | Pitch: {pitch:7.2f}°")
            print(f"Gyro (deg/s) corrigido: ace_roll={gyro['x']:+.3f}  ace_pitch={gyro['y']:+.3f}")

            # opcional: calcular dt se quiser integrar
            t = time.time()
            dt = t - prev_t
            prev_t = t

            time.sleep(1)
    except KeyboardInterrupt:
        print("Encerrando...")


def inicialization(time, delay = 100):
    bias = calibrate_gyro(samples=time * delay, delay=1 / delay)  # ~6 segundos

    return bias


def get_data(bias, time=time.time()):
    prev_t = time
    accel = mpu.get_accel_data()  # em g
    gyro_raw = mpu.get_gyro_data()  # em deg/s

    gyro = {
        'x': gyro_raw['x'] - bias['x'],
        'y': gyro_raw['y'] - bias['y'],
        'z': gyro_raw['z'] - bias['z']
    }

    pitch, roll = get_pitch_roll(accel)

    # print("---")
    # print(f"Roll: {roll:7.2f}° | Pitch: {pitch:7.2f}°")
    # print(f"Gyro (deg/s) corrigido: ace_roll={gyro['x']:+.3f}  ace_pitch={gyro['y']:+.3f}")

    # # opcional: calcular dt se quiser integrar
    # t = time.time()
    # dt = t - prev_t
    # prev_t = t

    return {"pitch": pitch, "roll": roll, "ace_pitch": gyro['x'], "ace_roll": gyro['y']}

if __name__ == "__main__":
    loop_teste()
