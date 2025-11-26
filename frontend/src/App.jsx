import { useState, useRef } from "react";

function App() {
  const [sessionId, setSessionId] = useState(null);
  const [connected, setConnected] = useState(false);
  const pc = useRef(null);
  const remoteAudio = useRef(null);

  const startConversation = async () => {
    const res = await fetch("http://localhost:8000/sessions/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: "user_001",
        level: "beginner",
        topic: null
      })
    });

    const data = await res.json();
    setSessionId(data.session_id);

    const peer = new RTCPeerConnection({
      iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
    });
    pc.current = peer;

    peer.ontrack = (event) => {
      remoteAudio.current.srcObject = event.streams[0];
      remoteAudio.current.play();
    };

    peer.onicecandidate = (event) => {
      if (event.candidate) {
        fetch(`http://localhost:8000/sessions/${data.session_id}/ice-candidate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ candidate: event.candidate.toJSON() }),
        });
      }
    };

    await peer.setRemoteDescription({
      type: "offer",
      sdp: data.webrtc_offer
    });

    const answer = await peer.createAnswer();
    await peer.setLocalDescription(answer);

    await fetch(`http://localhost:8000/sessions/${data.session_id}/webrtc-answer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp_answer: answer.sdp }),
    });

    setConnected(true);
  };

  const stopConversation = async () => {
    if (sessionId) {
      await fetch(`http://localhost:8000/sessions/${sessionId}/stop`, {
        method: "POST",
      });
    }
    pc.current?.close();
    setConnected(false);
    setSessionId(null);
  };

  return (
    <div style={{ padding: "2rem" }}>
      <h1>AI Voice Test</h1>

      {!connected ? (
        <button onClick={startConversation}>Start Conversation</button>
      ) : (
        <button onClick={stopConversation}>Stop Conversation</button>
      )}

      <audio ref={remoteAudio} autoPlay />
    </div>
  );
}

export default App;
