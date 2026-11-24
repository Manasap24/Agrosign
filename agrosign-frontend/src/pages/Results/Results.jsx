


import "./Results.scss";
import { useState, useRef } from "react";
import { useLocation } from "react-router-dom";
import {
  FiGlobe,
  FiActivity,
  FiPlay,
  FiDownload,
} from "react-icons/fi";

function Results() {
  const location = useLocation();
  const videoRef = useRef(null);

  const data = location.state;

  if (!data) {
    return (
      <div style={{ padding: "40px", textAlign: "center" }}>
        <h2>No Translation Found</h2>
        <p>Please convert some text first.</p>
      </div>
    );
  }

  // Original Text
  const originalText = data.translations
    .map((item) => item.sentence)
    .join(" ");
  const meaningText = data.meaning || originalText;
  const responseGloss = Array.isArray(data.isl_gloss) ? data.isl_gloss : [];
  const sentenceGloss = data.translations
    .flatMap((item) => Array.isArray(item.isl_gloss) ? item.isl_gloss : []);
  const signSequenceGloss = (data.ideal_sign_sequence || [])
    .map((item) => typeof item === 'string' ? item : item?.concept_id || item?.concept)
    .filter(Boolean);
  // An empty array is truthy in JavaScript, so explicitly check for gloss tokens.
  // Older backend responses can fall back to concepts already in the playlist.
  const glossTokens = responseGloss.length > 0
    ? responseGloss
    : sentenceGloss.length > 0 ? sentenceGloss : signSequenceGloss;
  const missingSigns = [...new Map(
    (data.missing_sign_concepts || [])
      .filter((item) => item && item.video_available === false)
      .map((item) => [item.concept_id || item.concept, item.concept || item.concept_id])
  ).values()];

  // Detected Language
  const language = "English";

  // Main Detected Process
  const process =
    data.translations[0]?.process_name || "Unknown";

  // All detected processes received from backend
  const processList = data.process_sequence || [];

  // Video URLs received from backend
  const videoList = data.complete_video_sequence || [];

  // Playlist
  // Display keyword from video filename
  const playlist = videoList.map((video) => {
    const filename = video
      .split("/")
      .pop()
      .split("\\")
      .pop();

    const keyword = filename.replace(/\.[^/.]+$/, "");

    return {
      keyword: keyword,
      video: video,
    };
  });

  const [currentIndex, setCurrentIndex] = useState(0);

  const [currentVideo, setCurrentVideo] = useState(
    playlist.length > 0 ? playlist[0].video : ""
  );

  const [autoPlay, setAutoPlay] = useState(true);

  // Play selected video
  const playVideo = (index) => {
    setCurrentIndex(index);
    setCurrentVideo(playlist[index].video);
  };

  // Play playlist from beginning
  const playAll = () => {
    if (playlist.length > 0) {
      playVideo(0);
    }
  };

  // Play next video
  const playNext = () => {
    if (!autoPlay) return;

    if (currentIndex < playlist.length - 1) {
      const next = currentIndex + 1;

      setCurrentIndex(next);
      setCurrentVideo(playlist[next].video);
    }
  };

  return (
    <section className="results">
      <div className="results-card">

        <h2>Conversion Results</h2>

        {/* Plain-English meaning retained from the input sentence */}
        <div className="original">
          <label>English Meaning</label>

          <div className="text-box">
            {meaningText}
          </div>

        </div>

        {/* Meaning and ISL gloss */}
        <div className="original">
          <label>ISL Gloss (approximate sign order)</label>
          <div className="text-box">
            {glossTokens.length > 0 ? glossTokens.join(" → ") : "No gloss could be generated."}
          </div>
          {missingSigns.length > 0 && (
            <p className="missing-signs" role="status">
              No video available for: {missingSigns.join(", ")}
            </p>
          )}
        </div>

        {/* Information */}
        <div className="info-box">

          <div className="info">

            <FiGlobe className="icon" />

            <div>
              <span>Detected Language</span>
              <h4>{language}</h4>
            </div>

          </div>

          

        </div>

        {/* Detected Processes */}
        <div className="keywords">

          <h4>Detected Processes</h4>

          <div className="tags">

            {processList.map((item, index) => (
              <span key={index}>
                {item}
              </span>
            ))}

          </div>

        </div>

        {/* Video Section */}
        <div className="video-section">

          {/* Video Player */}
          <div className="video-player">

            <h4>Video Player</h4>

            {currentVideo ? (
              <video
                ref={videoRef}
                controls
                autoPlay
                width="100%"
                key={currentVideo}
                onEnded={playNext}
              >
                <source
                  src={currentVideo}
                  type="video/mp4"
                />

                Your browser does not support video.
              </video>
            ) : (
              <p>No video available.</p>
            )}

          </div>

          {/* Playlist */}
          <div className="playlist">

            <h4>
              Playlist ({playlist.length})
            </h4>

            <ul>

              {playlist.map((item, index) => (

                <li
                  key={index}
                  className={
                    currentIndex === index
                      ? "active"
                      : ""
                  }
                  onClick={() => playVideo(index)}
                >
                  {index + 1}. {item.keyword}
                </li>

              ))}

            </ul>

          </div>

        </div>

        {/* Buttons */}
        <div className="buttons">

          <button
            className="play"
            onClick={playAll}
          >
            <FiPlay />
            Play All
          </button>

          <button className="download">
            <FiDownload />
            Download Playlist
          </button>

          <button
            className="auto-play"
            onClick={() => setAutoPlay(!autoPlay)}
          >
            {autoPlay
              ? "🟢 Auto Play ON"
              : "⚪ Auto Play OFF"}
          </button>

        </div>

      </div>
    </section>
  );
}

export default Results;
