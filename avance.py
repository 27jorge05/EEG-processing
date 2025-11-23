import argparse
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
import numpy as np
import sys


def create_board(simulated: bool, port: str):
    params = BrainFlowInputParams()
    board_id = BoardIds.SYNTHETIC_BOARD.value if simulated else BoardIds.CYTON_BOARD.value
    if not simulated and port:
        params.serial_port = port
    return BoardShim(board_id, params)


def main():
    parser = argparse.ArgumentParser(description='Visualizador EEG (avance.py)')
    parser.add_argument('--port', type=str, default=None,
                        help='Puerto serial (ej: /dev/ttyUSB0). Si no se indica, usa simulador.')
    parser.add_argument('--sim', action='store_true', help='Forzar modo simulador (synthetic).')
    args = parser.parse_args()

    BoardShim.enable_dev_board_logger()

    simulated = bool(args.sim)
    board = None

    if simulated:
        print('Modo: simulador (synthetic)')
        board = create_board(True, None)
    else:
        port = args.port
        if port is None:
            print('No se proporcionó puerto, usando simulador.')
            simulated = True
            board = create_board(True, None)
        else:
            print(f'Usando puerto: {port} (si falla, caeremos a simulador)')
            board = create_board(False, port)

    try:
        board.prepare_session()
        board.start_stream()
    except Exception as e:
        print('Error preparando o arrancando la sesión de BrainFlow:', e)
        if not simulated:
            print('Cambiando a modo simulador...')
            try:
                board.release_session()
            except Exception:
                pass
            simulated = True
            board = create_board(True, None)
            try:
                board.prepare_session()
                board.start_stream()
            except Exception as e2:
                print('No fue posible iniciar el simulador:', e2)
                sys.exit(1)
        else:
            sys.exit(1)

    app = QtWidgets.QApplication([])
    win = pg.GraphicsLayoutWidget(show=True, title='EEG en tiempo real')
    win.resize(1000, 600)
    win.setWindowTitle('Gráfico en tiempo real - EEG')

    eeg_channels = BoardShim.get_eeg_channels(BoardIds.CYTON_BOARD.value) if not simulated else BoardShim.get_eeg_channels(BoardIds.SYNTHETIC_BOARD.value)

    plots = []
    curves = []
    for i, ch in enumerate(eeg_channels):
        p = win.addPlot(row=i, col=0)
        p.setLabel('left', f'Canal {ch}')
        p.showGrid(x=True, y=True)
        curve = p.plot(pen='y')
        plots.append(p)
        curves.append(curve)

    data_window = 250
    data = np.zeros((len(eeg_channels), data_window))

    def update():
        nonlocal data
        try:
            new_data = board.get_board_data()
        except Exception as e:
            print('Error leyendo datos del board:', e)
            return
        if new_data.shape[1] > 0:
            try:
                eeg_data = new_data[eeg_channels, :]
            except Exception:
                eeg_data = new_data[:len(eeg_channels), :]
            for i in range(len(eeg_channels)):
                k = eeg_data.shape[1]
                if k == 0:
                    continue
                data[i] = np.roll(data[i], -k)
                data[i, -k:] = eeg_data[i]
                curves[i].setData(data[i])

    timer = QtCore.QTimer()
    timer.timeout.connect(update)
    timer.start(100)

    try:
        QtWidgets.QApplication.instance().exec()
    finally:
        try:
            board.stop_stream()
        except Exception as e:
            print('Advertencia al detener el stream:', e)
        try:
            board.release_session()
        except Exception as e:
            print('Advertencia al liberar la sesión:', e)


if __name__ == '__main__':
    main()
