
import { useEffect, useRef, useState } from "react";

export function useAudioRecorder() {
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mountedRef = useRef(false);

  const [recording, setRecording] = useState(false);
  const [audio, setAudio] = useState<Blob | null>(null);
  const [error, setError] = useState<string | null>(null);

  function clearTimer() {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }

  function stopTracks() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }

  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;

      clearTimer();

      const recorder = recorderRef.current;

      if (recorder) {
        // Prevent callbacks from updating state after unmount.
        recorder.ondataavailable = null;
        recorder.onstop = null;
        recorder.onerror = null;

        if (recorder.state !== "inactive") {
          try {
            recorder.stop();
          } catch {
            // The recorder may already have stopped.
          }
        }
      }

      recorderRef.current = null;
      chunksRef.current = [];
      stopTracks();
    };
  }, []);

  async function startRecording() {
    if (recording || recorderRef.current?.state === "recording") {
      return;
    }

    setError(null);
    setAudio(null);

    if (
      !navigator.mediaDevices?.getUserMedia ||
      !window.MediaRecorder
    ) {
      setError("Audio recording is not supported by this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      // The component may have unmounted while permission was pending.
      if (!mountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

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
        clearTimer();

        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "application/octet-stream",
        });

        chunksRef.current = [];
        recorderRef.current = null;
        stopTracks();

        if (mountedRef.current) {
          setAudio(blob);
          setRecording(false);
        }
      };

      recorder.onerror = () => {
        clearTimer();

        recorder.onstop = null;
        recorderRef.current = null;
        chunksRef.current = [];

        stopTracks();

        if (mountedRef.current) {
          setError("Recording failed. Please try again.");
          setRecording(false);
        }
      };

      recorder.start();

      setRecording(true);

      timerRef.current = setTimeout(() => {
        if (recorder.state === "recording") {
          recorder.stop();
        }
      }, 30_000);
    } catch {
      clearTimer();
      stopTracks();

      if (mountedRef.current) {
        setError("Microphone access was denied or unavailable.");
        setRecording(false);
      }
    }
  }

  function stopRecording() {
    const recorder = recorderRef.current;

    if (recorder?.state === "recording") {
      try {
        recorder.stop();
      } catch {
        clearTimer();
        stopTracks();

        if (mountedRef.current) {
          setError("Could not stop the recording. Please try again.");
          setRecording(false);
        }
      }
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
