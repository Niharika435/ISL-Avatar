
import { useRef, useState } from "react";



export function useAudioRecorder() {
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [recording, setRecording] = useState(false);
  const [audio, setAudio] = useState<Blob | null>(null);
  const [error, setError] = useState<string | null>(null);

  function stopTracks() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }

  async function startRecording() {
    setError(null);
    setAudio(null);

    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError("Audio recording is not supported by this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      streamRef.current = stream;

      const mimeType = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
      ].find((type) => MediaRecorder.isTypeSupported(type));

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      recorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onstop = () => {
	if (timerRef.current) clearTimeout(timerRef.current);
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "application/octet-stream",
        });

        setAudio(blob);
        setRecording(false);
        stopTracks();
      };

      recorder.onerror = () => {
	if (timerRef.current) clearTimeout(timerRef.current);
        setError("Recording failed. Please try again.");
        setRecording(false);
        stopTracks();
      };

      recorder.start();
      setRecording(true);
	timerRef.current = setTimeout(() => {
  if (recorder.state === "recording") {
    recorder.stop();
  }
}, 30_000);
    } catch {
      stopTracks();
      setError("Microphone access was denied or unavailable.");
      setRecording(false);
    }
  }

  function stopRecording() {
    if (recorderRef.current?.state === "recording") {
      recorderRef.current.stop();
    }
  }

  return {
    recording,
    audio,
    error,
    startRecording,
    stopRecording,
  };
}
