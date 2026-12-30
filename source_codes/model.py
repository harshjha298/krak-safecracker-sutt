import soundfile as sf                                      #later to convert audios to spectrograms
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from scipy.signal import spectrogram

def audioModel(audioFile):                              #func to convert audio file to spectrograms
    x, sr = sf.read(audioFile)                                               #x--> sound as array of numbers [impulses can be identified accordingly];
    freq, time, spectrogr = spectrogram(x, fs=sr, nperseg=512, noverlap=448)    #sr--> sampling rate of sound: numbers in x array per second from 1.25 sec clips
    spectrogr = np.log(spectrogr + 1e-12)                                       #log scale adjusts the exponential differences between LOUDNESSES
    return spectrogr                                             #spectr initially is 2d array with loudness at each time and freq and fft makes it to spectrogram using spectrogram()

if __name__ == "__main__":
    spectrogr = audioModel("data/train/recordings/train_000001.wav")        #sample test audio to check spectrogram conversion
    print(spectrogr.shape, spectrogr.min(), spectrogr.max())
    plt.imshow(spectrogr, aspect="auto", origin="lower")            #plotting spectrogram using matplotlib's pyplot
    plt.colorbar()
    plt.xlabel("time step")
    plt.ylabel("frequency row")
    plt.ylim(70, 140)
    plt.show()