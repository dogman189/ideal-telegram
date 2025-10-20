import threading, time
import numpy as np
import sounddevice as sd
import serial
import tkinter as tk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from collections import deque

PORT = "COM6"  
BAUD = 9600
fs = 44100
buffer_seconds = 0.1

latest_val = 0

def serial_reader():
    global latest_val
    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        time.sleep(2)
    except Exception as e:
        print("Could not open serial port:", e)
        return
    print("Serial open", PORT)
    while True:
        try:
            line = ser.readline().decode(errors='ignore').strip()
            if not line:
                continue
            
            s = ''.join(ch for ch in line if ch.isdigit())
            if s:
                latest_val = int(s)
        except Exception:
            pass

def audio_callback(outdata, frames, time_, status):
    global latest_val
    if status:
        
        pass
    t = (np.arange(frames) + audio_callback.frame) / fs
    audio_callback.frame += frames
    
    freq = np.interp(latest_val, [0, 1023], [150, 3000])
    amp  = np.interp(latest_val, [0, 1023], [0.02, 0.35])
    outdata[:] = (amp * np.sin(2*np.pi*freq*t)).reshape(-1,1)
audio_callback.frame = 0

def main():
    t = threading.Thread(target=serial_reader, daemon=True)
    t.start()
    print("Starting audio stream. Make noise near mic.")
    
    stream = sd.OutputStream(channels=1, samplerate=fs, callback=audio_callback, blocksize=1024)
    stream.start()
    
    root = tk.Tk()
    root.title("Arduino Data Monitor")
    
    value_label = tk.Label(root, text="Value: 0", font=("Arial", 14))
    value_label.pack(pady=10)
    
    freq_label = tk.Label(root, text="Frequency: 0.00 Hz", font=("Arial", 14))
    freq_label.pack(pady=10)
    
    amp_label = tk.Label(root, text="Amplitude: 0.00", font=("Arial", 14))
    amp_label.pack(pady=10)
    
    # Matplotlib integration
    fig = plt.Figure(figsize=(6, 4), dpi=100)
    ax = fig.add_subplot(111)
    ax.set_title("Sensor Value over Time")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Value")
    ax.set_ylim(0, 1023)
    
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.draw()
    canvas.get_tk_widget().pack(pady=10)
    
    data = deque(maxlen=200)  # Keep last 200 points
    times = deque(maxlen=200)
    start_time = time.time()
    
    def update_labels():
        global latest_val
        value_label.config(text=f"Value: {latest_val}")
        
        freq = np.interp(latest_val, [0, 1023], [150, 3000])
        freq_label.config(text=f"Frequency: {freq:.2f} Hz")
        
        amp = np.interp(latest_val, [0, 1023], [0.02, 0.35])
        amp_label.config(text=f"Amplitude: {amp:.2f}")
        
        # Update plot
        current_time = time.time() - start_time
        times.append(current_time)
        data.append(latest_val)
        
        ax.cla()
        ax.plot(times, data, color='blue')
        ax.set_title("Sensor Value over Time")
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Value")
        ax.set_ylim(0, 1023)
        if times:
            ax.set_xlim(max(0, times[-1] - 20), times[-1] + 1)  # Show last 20 seconds
        canvas.draw()
        
        root.after(100, update_labels)  # Update every 100 ms
    
    update_labels()
    
    def on_closing():
        stream.stop()
        stream.close()
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()