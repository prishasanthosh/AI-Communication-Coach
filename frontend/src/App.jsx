// frontend/src/App.jsx
import { useState, useRef, useEffect } from "react";
import "./App.css";

const API_KEY = "EDJ1l-28wDh2h18UlrQAmOg23VOvANClgShoTx2Isf4";
const BASE_URL = "http://localhost:8000";

function App() {
  // Session State
  const [sessionId, setSessionId] = useState(null);
  const [connected, setConnected] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState("disconnected"); // disconnected, connecting, connected, error
  const [isSessionActive, setIsSessionActive] = useState(false);

  // App Content State
  const [loadingStatus, setLoadingStatus] = useState(null); // "Generating...", "Analyzing..."
  const [scenario, setScenario] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [timeLeft, setTimeLeft] = useState(null);

  // User Configuration
  const [selectedUserId, setSelectedUserId] = useState("user_001");
  const [selectedLevel, setSelectedLevel] = useState("beginner");
  const [topic, setTopic] = useState("");

  // Debug State
  const [showDebug, setShowDebug] = useState(false);
  const [dcState, setDcState] = useState("closed");
  const [lastMsg, setLastMsg] = useState(null);

  // WebRTC Refs
  const pcRef = useRef(null);
  const remoteAudioRef = useRef(null);
  const localStreamRef = useRef(null);

  // --- API Helper ---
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

  // --- Core Functions ---

  async function startConversation(reuseScenario = false) {
    // Reset States
    setConnectionStatus("connecting");
    setLoadingStatus("Initializing...");
    // Only clear scenario if we are NOT reusing it
    if (!reuseScenario) {
      setScenario(null);
    }
    setFeedback(null);
    setTimeLeft(null);

    try {
      // 1. Get Mic
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        localStreamRef.current = stream;
      } catch (err) {
        console.warn("Mic error:", err);
        // Continue without mic (listen-only?) or fail. 
        // For coach, mic is essential, but we won't block UI for now.
      }

      // 2. Start Session on Backend
      const payload = {
        user_id: selectedUserId,
        level: selectedLevel,
        topic: topic || null,
      };

      if (reuseScenario && scenario) {
        console.log("Reusing scenario:", scenario.title);
        payload.existing_scenario = scenario;
      }

      const startResp = await apiPost("/sessions/start", payload);

      if (!startResp.ok) throw new Error("Failed to start session on backend");

      const { session_id, webrtc_offer, scenario: returnedScenario } = startResp.json;
      setSessionId(session_id);
      setIsSessionActive(true);

      // Immediate Scenario Display
      if (returnedScenario) {
        setScenario(returnedScenario);
        setLoadingStatus(null);
      }

      // 3. WebRTC Setup
      const pc = new RTCPeerConnection({
        iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
      });
      pcRef.current = pc;

      // 3.1 Data Channel (for real-time events)
      // Client is the Answerer, so we wait for the Offerer (Server) to create the channel.
      pc.ondatachannel = (ev) => {
        console.log("Received Data Channel:", ev.channel.label);
        setupDataChannel(ev.channel);
      };

      // 3.2 Add Local Audio
      if (localStreamRef.current) {
        localStreamRef.current.getTracks().forEach(track => pc.addTrack(track, localStreamRef.current));
      }

      // 3.3 Handle Remote Audio
      pc.ontrack = (event) => {
        console.log("Received remote track:", event.track.kind, event.streams);
        if (event.track.kind === 'audio') {
          const stream = event.streams[0] || new MediaStream([event.track]);
          if (remoteAudioRef.current) {
            remoteAudioRef.current.srcObject = stream;
            console.log("Assigned audio stream to player", stream);

            // Unlock audio context if needed
            const playAudio = async () => {
              try {
                await remoteAudioRef.current.play();
                console.log("Audio playing successfully. Volume:", remoteAudioRef.current.volume);
              } catch (e) {
                console.error("Audio autoplay blocked or failed:", e);
              }
            };
            playAudio();
          }
        }
      };

      // 3.4 ICE Candidates
      pc.onicecandidate = async (event) => {
        if (event.candidate) {
          const payload = event.candidate.toJSON ? event.candidate.toJSON() : event.candidate;
          await apiPost(`/sessions/${session_id}/ice-candidate`, { candidate: payload });
        }
      };

      // 3.5 Connection State Monitor
      pc.onconnectionstatechange = () => {
        const state = pc.connectionState;
        console.log("Connection State:", state);
        if (state === "connected") {
          setConnectionStatus("connected");
          setConnected(true);
          setLoadingStatus(null); // Ready
        } else if (["disconnected", "failed", "closed"].includes(state)) {
          setConnectionStatus("disconnected");
          setConnected(false);
          setIsSessionActive(false);
        }
      };

      // 4. Offer/Answer Handshake
      await pc.setRemoteDescription({ type: "offer", sdp: webrtc_offer });
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);
      await apiPost(`/sessions/${session_id}/webrtc-answer`, { sdp: answer.sdp });

    } catch (err) {
      console.error(err);
      setConnectionStatus("error");
      setLoadingStatus(null);
      setIsSessionActive(false);
      alert("Error starting session: " + err.message);
    }
  }

  function setupDataChannel(dc) {
    dc.onopen = () => { setDcState("open"); console.log("DC Open"); };
    dc.onclose = () => setDcState("closed");
    dc.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      console.log("DC Msg:", msg);
      setLastMsg(msg);

      // Handle Events
      switch (msg.type) {
        case "tool-start":
          if (msg.tool === "scenario_generation") setLoadingStatus("Generating your practice scenario...");
          if (msg.tool === "feedback_generation") setLoadingStatus("Analyzing your performance...");
          break;
        case "scenario-generated":
          console.log("✅ Scenario received from backend:", msg.data);
          setLoadingStatus(null);
          setScenario(msg.data);
          break;
        case "feedback-generated":
          console.log("Feedback received, stopping session.");
          setLoadingStatus(null);
          setFeedback(msg.data);
          setIsSessionActive(false);
          setConnected(false);
          // Close PC to release resources
          if (pcRef.current) {
            pcRef.current.close();
            pcRef.current = null;
          }
          break;
        case "time-remaining":
          setTimeLeft(msg.data);
          break;
        default:
          break;
      }
    };
  }

  async function stopConversation() {
    if (!sessionId) return;
    try {
      setLoadingStatus("Stopping...");
      await apiPost(`/sessions/${sessionId}/stop`, {});
      // We expect the feedback to arrive via Data Channel or we can poll if fails.
      // But let's rely on the real-time flow first.
    } catch (err) {
      console.error(err);
    }
    // Do not verify cleanup yet, let the DC "feedback-generated" message handle the UI transition
    // fallback:
    setTimeout(() => {
      if (!feedback) setLoadingStatus(null); // clear stuck loading if no feedback calls back
    }, 5000);
  }

  function resetSession() {
    setScenario(null);
    setFeedback(null);
    setSessionId(null);
    setConnectionStatus("disconnected");
    setIsSessionActive(false);
    // clean up WebRTC
    pcRef.current?.close();
    pcRef.current = null;
  }

  // --- UI Render Helpers ---

  // Helper to render stars or score bar
  const ScoreBadge = ({ score, label }) => {
    // assuming score is out of 10
    const colorClass = score >= 8 ? "text-green-600" : score >= 5 ? "text-yellow-600" : "text-red-600";
    return (
      <div className="overall-score-box">
        <span className="metric-label">{label}</span>
        <span className="score-value">{score}</span>
        <span className="score-denominator">/ 10</span>
      </div>
    );
  };

  return (
    <div className="app-container">
      <header>
        <h1>AI Communication Coach</h1>
        <p>Interactive English Practice with Real-time Feedback</p>
      </header>

      {/* Connectivity Status Bar */}
      <div className="status-bar">
        <div className="status-indicator">
          <span className={`status-dot ${connectionStatus}`}></span>
          {connectionStatus.toUpperCase()}
        </div>
        <div className="status-indicator">
          {isSessionActive ? "🎙️ LIVE" : "💤 IDLE"}
        </div>
        {isSessionActive && timeLeft !== null && (
          <div className="status-indicator timer">
            ⏳ {Math.floor(timeLeft)}:{String(Math.round((timeLeft % 1) * 60)).padStart(2, '0')}
          </div>
        )}
      </div>

      {!isSessionActive && !feedback && (
        <div className="controls-section">
          <div className="control-group">
            <label>User Profile</label>
            <select value={selectedUserId} onChange={(e) => setSelectedUserId(e.target.value)}>
              <option value="user_001">Anika (Beginner)</option>
              <option value="user_002">Rahul (Intermediate)</option>
              <option value="user_003">Sophia (Advanced)</option>
            </select>
          </div>
          <div className="control-group">
            <label>Proficiency</label>
            <select value={selectedLevel} onChange={(e) => setSelectedLevel(e.target.value)}>
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <div className="control-group">
            <label>Topic (Optional)</label>
            <input
              type="text"
              placeholder="e.g. Job Interview, Travel"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
          </div>
        </div>
      )}

      <div className="action-area">
        {!isSessionActive ? (
          !feedback && (
            <button className="btn-primary" onClick={startConversation} disabled={connectionStatus === 'connecting'}>
              {connectionStatus === 'connecting' ? "Connecting..." : "Start Practice Session"}
            </button>
          )
        ) : (
          <button className="btn-danger" onClick={stopConversation}>
            End Conversation
          </button>
        )}
      </div>

      {/* Loading Indicator */}
      {loadingStatus && (
        <div className="loading-box">
          <div className="spinner"></div>
          <h3>{loadingStatus}</h3>
        </div>
      )}

      {/* Scenario Card */}
      {scenario && (
        <div className="scenario-card" style={{ opacity: isSessionActive ? 1 : 0.6 }}>
          <span className="scenario-meta">⏱️ {scenario.duration} Minutes</span>
          <h2>{scenario.title}</h2>
          <p className="scenario-desc">{scenario.description}</p>
        </div>
      )}

      {/* Feedback Report */}
      {feedback && (
        <div className="feedback-report">
          <div className="feedback-header">
            <h2>FEEDBACK DISPLAYED TO USER</h2>
            <p className="feedback-subtitle">User reviews performance analysis in text format</p>

            {/* Overall Scores */}
            {feedback.overall_scores && (
              <div className="overall-scores-grid">
                <ScoreBadge score={feedback.overall_scores.fluency} label="Fluency" />
                <ScoreBadge score={feedback.overall_scores.pronunciation} label="Pronunciation" />
                <ScoreBadge score={feedback.overall_scores.grammar} label="Grammar" />
                <ScoreBadge score={feedback.overall_scores.vocabulary} label="Vocabulary" />
              </div>
            )}

            {/* Overall Summary */}
            {feedback.overall_summary && (
              <div className="overall-summary-card">
                <h3>Coach's Summary</h3>
                <p>{feedback.overall_summary}</p>
              </div>
            )}
          </div>

          <div className="feedback-details">
            {/* Fluency Metrics */}
            {feedback.fluency_analysis && (
              <div className="feedback-section">
                <h3>• Fluency Metrics</h3>
                <div className="feedback-content">
                  <p><strong>Speaking Rate:</strong> {feedback.fluency_analysis.speaking_rate}</p>
                  <p><strong>Pauses:</strong> {feedback.fluency_analysis.long_pauses} long pauses detected</p>
                  {feedback.fluency_analysis.pause_fillers && feedback.fluency_analysis.pause_fillers.length > 0 && (
                    <p><strong>Fillers used:</strong> {feedback.fluency_analysis.pause_fillers.join(", ")}</p>
                  )}
                </div>
              </div>
            )}

            {/* Mispronounced Words */}
            {feedback.pronunciation && feedback.pronunciation.mispronounced_words && feedback.pronunciation.mispronounced_words.length > 0 && (
              <div className="feedback-section">
                <h3>• Mispronounced Words</h3>
                <div className="feedback-content">
                  <ul className="feedback-list">
                    {feedback.pronunciation.mispronounced_words.map((item, idx) => (
                      <li key={idx}>
                        <span className="word-error">{item.word}</span>
                        {item.accuracy_score && <span className="score-mini">({item.accuracy_score}%)</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* Grammar Corrections */}
            {feedback.grammar_analysis && feedback.grammar_analysis.errors && feedback.grammar_analysis.errors.length > 0 && (
              <div className="feedback-section">
                <h3>• Grammar Corrections</h3>
                <div className="feedback-content">
                  <ul className="feedback-list">
                    {feedback.grammar_analysis.errors.map((err, idx) => (
                      <li key={idx}>
                        <div className="grammar-item">
                          <span className="incorrect">❌ {err.error}</span>
                          <span className="correct">✅ {err.correction}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* Vocabulary Suggestions */}
            {feedback.vocabulary_analysis && feedback.vocabulary_analysis.suggestions && feedback.vocabulary_analysis.suggestions.length > 0 && (
              <div className="feedback-section">
                <h3>• Vocabulary Suggestions</h3>
                <div className="feedback-content">
                  <ul className="feedback-list">
                    {feedback.vocabulary_analysis.suggestions.map((sugg, idx) => (
                      <li key={idx}>
                        <div className="vocab-item">
                          <span>Use <strong>{sugg.better_alternative}</strong> instead of <em>{sugg.word}</em></span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>

          <div className="action-area" style={{ marginTop: "2rem", display: "flex", gap: "1rem", justifyContent: "center" }}>
            <button className="btn-secondary" onClick={() => startConversation(true)}>
              Practice Same Scenario
            </button>
            <button className="btn-primary" onClick={resetSession}>
              New Scenario
            </button>
          </div>
        </div>
      )}

      <div style={{ opacity: 0, height: 0, overflow: "hidden" }}>
        <audio ref={remoteAudioRef} autoPlay />
      </div>

      <div className="debug-toggle">
        <a onClick={() => setShowDebug(!showDebug)}>{showDebug ? "Hide Debug Info" : "Show Console"}</a>
        {showDebug && (
          <div className="debug-panel">
            <p>Session ID: {sessionId}</p>
            <p>Data Channel: {dcState}</p>
            <p>Last Msg: {JSON.stringify(lastMsg)}</p>
          </div>
        )}
      </div>

    </div>
  );
}

export default App;
