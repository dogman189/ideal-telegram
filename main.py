import threading, time
import numpy as np
import pyaudio as pa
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
audio_buffer = deque(maxlen=8192)  # Buffer for audio samples for visualization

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

def audio_callback(in_data, frame_count, time_info, status):
    global latest_val, audio_buffer
    t = (np.arange(frame_count) + audio_callback.frame) / fs
    audio_callback.frame += frame_count
    
    freq = np.interp(latest_val, [0, 1023], [150, 3000])
    amp  = np.interp(latest_val, [0, 1023], [0.02, 0.35])
    data = amp * np.sin(2 * np.pi * freq * t)
    
    audio_buffer.extend(data)
    
    return (data.astype(np.float32).tobytes(), pa.paContinue)
audio_callback.frame = 0

def main():
    global p, stream
    p = pa.PyAudio()
    t = threading.Thread(target=serial_reader, daemon=True)
    t.start()
    print("Starting audio stream. Make noise near mic.")
    
    stream = p.open(format=pa.paFloat32, channels=1, rate=fs, output=True,
                    frames_per_buffer=1024, stream_callback=audio_callback)
    
    root = tk.Tk()
    root.title("Arduino Data Monitor")
    
    value_label = tk.Label(root, text="Value: 0", font=("Arial", 14))
    value_label.pack(pady=10)
    
    freq_label = tk.Label(root, text="Frequency: 0.00 Hz", font=("Arial", 14))
    freq_label.pack(pady=10)
    
    amp_label = tk.Label(root, text="Amplitude: 0.00", font=("Arial", 14))
    amp_label.pack(pady=10)
    
    # Matplotlib integration
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6, 8), dpi=100)
    ax1.set_title("Sensor Value over Time")
    ax1.set_xlabel("Time (s)")
    ax1.set_ylabel("Value")
    ax1.set_ylim(0, 1023)
    
    ax2.set_title("Audio Spectrum")
    ax2.set_xlabel("Frequency (Hz)")
    ax2.set_ylabel("Amplitude")
    ax2.set_xlim(0, 5000)
    
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.draw()
    canvas.get_tk_widget().pack(pady=10)
    
    sensor_data = deque(maxlen=200)  # Keep last 200 points
    times = deque(maxlen=200)
    start_time = time.time()
    
    def update_labels():
        global latest_val, audio_buffer
        value_label.config(text=f"Value: {latest_val}")
        
        freq = np.interp(latest_val, [0, 1023], [150, 3000])
        freq_label.config(text=f"Frequency: {freq:.2f} Hz")
        
        amp = np.interp(latest_val, [0, 1023], [0.02, 0.35])
        amp_label.config(text=f"Amplitude: {amp:.2f}")
        
        # Update sensor plot
        current_time = time.time() - start_time
        times.append(current_time)
        sensor_data.append(latest_val)
        
        ax1.cla()
        ax1.plot(times, sensor_data, color='blue')
        ax1.set_title("Sensor Value over Time")
        ax1.set_xlabel("Time (s)")
        ax1.set_ylabel("Value")
        ax1.set_ylim(0, 1023)
        if times:
            ax1.set_xlim(max(0, times[-1] - 20), times[-1] + 1)  # Show last 20 seconds
        
        # Update audio spectrum
        if len(audio_buffer) > 0:
            audio_array = np.array(audio_buffer)
            fft = np.abs(np.fft.rfft(audio_array))
            freqs = np.fft.rfftfreq(len(audio_array), 1 / fs)
            
            ax2.cla()
            ax2.plot(freqs, fft, color='red')
            ax2.set_title("Audio Spectrum")
            ax2.set_xlabel("Frequency (Hz)")
            ax2.set_ylabel("Amplitude")
            ax2.set_xlim(0, 5000)
        
        canvas.draw()
        
        root.after(10, update_labels)  # Update every 100 ms
    
    update_labels()
    
    def on_closing():
        stream.stop_stream()
        stream.close()
        p.terminate()
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()