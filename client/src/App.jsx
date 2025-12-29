import React, { useState, useEffect, useRef } from 'react';
import { Mic, MicOff, Volume2 } from 'lucide-react';
import ChatInterface from './components/ChatInterface';
import AudioRecorder from './components/AudioRecorder';

function App() {
  const [messages, setMessages] = useState([
    { role: 'system', content: 'Ready to help.' }
  ]);
  const [status, setStatus] = useState('idle'); // idle, listening, thinking, speaking

  const addMessage = (role, content) => {
    setMessages(prev => {
      const last = prev[prev.length - 1];
      if (last.role === role && role === 'assistant') {
        // Append to last assistant message if it's streaming
        return [...prev.slice(0, -1), { ...last, content: last.content + content }];
      }
      return [...prev, { role, content }];
    });
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-2xl bg-gray-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col h-[80vh]">

        {/* Header */}
        <div className="p-4 bg-gray-700 flex items-center justify-between">
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Volume2 className="w-6 h-6 text-blue-400" />
            Voice Assistant
          </h1>
          <div className="flex items-center gap-2">
            <span className={`w-3 h-3 rounded-full ${status === 'listening' ? 'bg-red-500 animate-pulse' :
                status === 'thinking' ? 'bg-yellow-500 animate-bounce' :
                  status === 'speaking' ? 'bg-green-500' : 'bg-gray-500'
              }`} />
            <span className="text-sm text-gray-300 capitalize">{status}</span>
          </div>
        </div>

        {/* Chat Area */}
        <ChatInterface messages={messages} />

        {/* Controls */}
        <div className="p-6 bg-gray-700 flex justify-center">
          <AudioRecorder
            onStatusChange={setStatus}
            onMessage={(role, content) => addMessage(role, content)}
          />
        </div>
      </div>
    </div>
  );
}

export default App;
