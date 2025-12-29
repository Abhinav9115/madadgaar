import React, { useState, useEffect, useRef } from 'react';
import { Mic, MicOff } from 'lucide-react';
import { downsampleBuffer, floatTo16BitPCM } from '../utils/audioUtils';

const SAMPLE_RATE = 16000;

function AudioRecorder({ onStatusChange, onMessage }) {
    const [isRecording, setIsRecording] = useState(false);
    const wsRef = useRef(null);
    const audioContextRef = useRef(null);
    const processorRef = useRef(null);
    const streamRef = useRef(null);
    const audioQueueRef = useRef([]);
    const isPlayingRef = useRef(false);

    useEffect(() => {
        // Connect WebSocket
        const ws = new WebSocket('ws://localhost:8000/ws/audio');
        ws.binaryType = 'arraybuffer';

        ws.onopen = () => {
            console.log('Connected to WebSocket');
        };

        ws.onmessage = async (event) => {
            const data = event.data;

            if (data instanceof ArrayBuffer) {
                // Audio data (MP3)
                audioQueueRef.current.push(data);
                playNextInQueue();
            } else {
                // JSON message
                try {
                    const msg = JSON.parse(data);
                    if (msg.type === 'status') {
                        onStatusChange(msg.content);
                    } else if (msg.type === 'transcription') {
                        onMessage('user', msg.content);
                    } else if (msg.type === 'text_delta') {
                        onMessage('assistant', msg.content);
                    } else if (msg.type === 'error') {
                        console.error('Server error:', msg.content);
                    }
                } catch (e) {
                    console.error('Error parsing message:', e);
                }
            }
        };

        wsRef.current = ws;

        return () => {
            ws.close();
            stopRecording();
        };
    }, []);

    const playNextInQueue = async () => {
        if (isPlayingRef.current || audioQueueRef.current.length === 0) return;

        isPlayingRef.current = true;
        onStatusChange('speaking');

        const audioData = audioQueueRef.current.shift();

        try {
            if (!audioContextRef.current) {
                audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)();
            }

            const audioCtx = audioContextRef.current;
            const buffer = await audioCtx.decodeAudioData(audioData);
            const source = audioCtx.createBufferSource();
            source.buffer = buffer;
            source.connect(audioCtx.destination);

            source.onended = () => {
                isPlayingRef.current = false;
                if (audioQueueRef.current.length > 0) {
                    playNextInQueue();
                } else {
                    onStatusChange('idle');
                }
            };

            source.start(0);
        } catch (e) {
            console.error('Playback error:', e);
            isPlayingRef.current = false;
            playNextInQueue();
        }
    };

    const startRecording = async () => {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            streamRef.current = stream;

            if (!audioContextRef.current) {
                audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)();
            }

            const audioCtx = audioContextRef.current;
            const source = audioCtx.createMediaStreamSource(stream);

            // Use ScriptProcessor (deprecated but simple) or AudioWorklet
            const processor = audioCtx.createScriptProcessor(4096, 1, 1);
            processorRef.current = processor;

            processor.onaudioprocess = (e) => {
                if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

                const inputData = e.inputBuffer.getChannelData(0);
                const downsampled = downsampleBuffer(inputData, audioCtx.sampleRate, SAMPLE_RATE);

                const buffer = new ArrayBuffer(downsampled.length * 2);
                const view = new DataView(buffer);
                floatTo16BitPCM(view, 0, downsampled);

                wsRef.current.send(buffer);
            };

            source.connect(processor);
            processor.connect(audioCtx.destination); // Needed for Chrome to activate processor

            setIsRecording(true);
            onStatusChange('listening');

        } catch (e) {
            console.error('Error starting recording:', e);
        }
    };

    const stopRecording = () => {
        if (streamRef.current) {
            streamRef.current.getTracks().forEach(track => track.stop());
            streamRef.current = null;
        }
        if (processorRef.current) {
            processorRef.current.disconnect();
            processorRef.current = null;
        }
        setIsRecording(false);
        onStatusChange('idle');
    };

    const toggleRecording = () => {
        if (isRecording) {
            stopRecording();
        } else {
            startRecording();
        }
    };

    return (
        <button
            onClick={toggleRecording}
            className={`p-4 rounded-full transition-all duration-300 ${isRecording
                    ? 'bg-red-500 hover:bg-red-600 shadow-[0_0_20px_rgba(239,68,68,0.5)]'
                    : 'bg-blue-500 hover:bg-blue-600 shadow-lg'
                }`}
        >
            {isRecording ? (
                <MicOff className="w-8 h-8 text-white" />
            ) : (
                <Mic className="w-8 h-8 text-white" />
            )}
        </button>
    );
}

export default AudioRecorder;
