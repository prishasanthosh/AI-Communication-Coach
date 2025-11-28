// frontend/src/App.jsx
import { useState, useRef } from "react";

const API_KEY = "your-secret-api-key-here";
const BASE_URL = "http://localhost:8000";

function App() {
  const [sessionId, setSessionId] = useState(null);
  const [connected, setConnected] = useState(false);
  const [status, setStatus] = useState("idle");
  const pcRef = useRef(null);
  const remoteAudioRef = useRef(null);
  const localStreamRef = useRef(null);

  // helper: POST wrapper with API key + error handling
  async function apiPost(path, body) {
    const res = await fetch(`${BASE_URL}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
      },
      body: JSON.stringify(body),
    });
    const text = await res.text();
    try {
      return { ok: res.ok, status: res.status, json: text ? JSON.parse(text) : {} };
    } catch (err) {
      return { ok: res.ok, status: res.status, text };
    }
  }

  async function startConversation() {
    setStatus("starting");
    try {
      // 1) Get microphone access and keep local track reference
      try {
        const mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        localStreamRef.current = mediaStream;
        // optionally show a local preview or meter in UI
      } catch (err) {
        console.warn("Microphone unavailable. Proceeding without local audio.", err);
        localStreamRef.current = null;
      }

      // 2) Call backend to create session + server-side offer
      const startResp = await apiPost("/sessions/start", {
        user_id: "user_001",
        level: "beginner",
        topic: null,
      });

      if (!startResp.ok) {
        const errBody = startResp.json ?? startResp.text;
        throw new Error(`Start session failed: ${startResp.status} ${JSON.stringify(errBody)}`);
      }

      const { session_id, webrtc_offer } = startResp.json;
      setSessionId(session_id);

      // 3) Create RTCPeerConnection and attach local tracks (if present)
      const pc = new RTCPeerConnection({
        iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
      });
      pcRef.current = pc;

      // Attach local audio track so server receives audio
      if (localStreamRef.current) {
        for (const track of localStreamRef.current.getTracks()) {
          pc.addTrack(track, localStreamRef.current);
        }
      }

      // Remote stream playback
      pc.ontrack = (event) => {
        if (remoteAudioRef.current) {
          // the server may send an audio stream — connect it to the audio element
          remoteAudioRef.current.srcObject = event.streams[0];
        }
      };

      // Send local ICE candidates to backend
      pc.onicecandidate = async (event) => {
        if (!event.candidate) return;
        // Convert candidate to JSON-friendly structure
        const candidatePayload = event.candidate.toJSON ? event.candidate.toJSON() : event.candidate;
        try {
          const iceResp = await apiPost(`/sessions/${session_id}/ice-candidate`, {
            candidate: candidatePayload,
          });
          if (!iceResp.ok) {
            console.warn("Server ICE candidate response:", iceResp.status, iceResp.json ?? iceResp.text);
          }
        } catch (err) {
          console.error("Failed to send ICE candidate:", err);
        }
      };

      // 4) Set remote description to the server offer
      await pc.setRemoteDescription({ type: "offer", sdp: webrtc_offer });

      // 5) Create answer locally
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);

      // 6) Send the SDP answer back to backend (server expects sdp string)
      const answerResp = await apiPost(`/sessions/${session_id}/webrtc-answer`, {
        sdp_answer: answer.sdp,
      });

      if (!answerResp.ok) {
        throw new Error(
          `webrtc-answer failed: ${answerResp.status} ${JSON.stringify(answerResp.json ?? answerResp.text)}`
        );
      }

      // 7) Monitor connection state
      pc.onconnectionstatechange = () => {
        console.log("PC state:", pc.connectionState);
        if (pc.connectionState === "connected") {
          setStatus("connected");
          setConnected(true);
        } else if (["disconnected", "failed", "closed"].includes(pc.connectionState)) {
          setStatus(pc.connectionState);
          setConnected(false);
        }
      };

      setStatus("waiting_for_ice");
      // done — server and client will exchange ICE via the /ice-candidate endpoint
    } catch (err) {
      console.error("Start conversation error:", err);
      setStatus("error");
      alert(`Failed to start conversation: ${err.message}`);
      cleanup();
    }
  }

  async function stopConversation() {
    try {
      if (sessionId) {
        const res = await apiPost(`/sessions/${sessionId}/stop`, {});
        console.log("Stop response:", res);
      }
    } catch (err) {
      console.warn("Error stopping session:", err);
    } finally {
      cleanup();
      setConnected(false);
      setSessionId(null);
      setStatus("stopped");
    }
  }

  function cleanup() {
    try {
      pcRef.current?.close();
    } catch (e) {
      /* ignore */
    }
    pcRef.current = null;

    // stop local media tracks
    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach((t) => t.stop());
      localStreamRef.current = null;
    }
    if (remoteAudioRef.current) {
      remoteAudioRef.current.srcObject = null;
    }
  }

  return (
    <div style={{ padding: "2rem" }}>
      <h1>AI Voice Test (Fixed WebRTC)</h1>

      <p>Status: <strong>{status}</strong></p>

      {!connected ? (
        <button onClick={startConversation}>Start Conversation</button>
      ) : (
        <button onClick={stopConversation}>Stop Conversation</button>
      )}

      <div style={{ marginTop: 16 }}>
        <audio ref={remoteAudioRef} autoPlay controls />
      </div>

      <div style={{ marginTop: 12, fontSize: 13, color: "#888" }}>
        <div>Session id: {sessionId ?? "—"}</div>
        <div>Note: open the browser console to see ICE / connection logs.</div>
      </div>
    </div>
  );
}

export default App;
