
import { useState } from "react";
import { API_URL } from "../config";
import Sidebar from "../components/Sidebar";
import "./FractureDetection.css";

function FractureDetection() {
    const [image, setImage] = useState(null);
    const [preview, setPreview] = useState("");
    const [imageSize, setImageSize] = useState({
        width: 0,
        height: 0,
    });
    const [imageType, setImageType] = useState("hand");
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState("");

    function handleImageChange(event) {
        const file = event.target.files?.[0];

        setResult(null);
        setError("");
        setImage(null);
        setPreview("");
        setImageSize({ width: 0, height: 0 });

        if (!file) return;

        if (!["image/jpeg", "image/png"].includes(file.type)) {
            setError("Please choose a JPG or PNG X-ray image.");
            event.target.value = "";
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            setError("Image must be 10 MB or smaller.");
            event.target.value = "";
            return;
        }

        setImage(file);
        setPreview(URL.createObjectURL(file));
    }

    async function handleSubmit(event) {
        event.preventDefault();

        if (!image) {
            setError("Please select an X-ray image first.");
            return;
        }

        setLoading(true);
        setError("");
        setResult(null);

        try {
            const formData = new FormData();
            formData.append("image", image);
            formData.append("image_type", imageType);

            const response = await fetch(
                `${API_URL}/api/predict-fracture/`,
                {
                    method: "POST",
                    body: formData,
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error || "Fracture analysis failed."
                );
            }

            setResult(data);
        } catch (err) {
            setError(
                err.message ||
                "Unable to connect to the server. Please try again."
            );
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="fracture-page">
            <Sidebar />

            <main className="chest-content">
                <div className="chest-container">
                    <header className="chest-header">
                        <h1>Fracture Detection</h1>
                        <p>
                            Upload a hand or leg X-ray to view the
                            experimental fracture detection model's output.
                        </p>
                    </header>

                    <section className="chest-upload-card">
                        <form onSubmit={handleSubmit}>
                            <label htmlFor="fracture-image-type">
                                Select X-ray body region
                            </label>

                            <select
                                id="fracture-image-type"
                                value={imageType}
                                onChange={(event) => {
                                    setImageType(event.target.value);
                                    setResult(null);
                                    setError("");
                                }}
                            >
                                <option value="hand">Hand X-ray</option>
                                <option value="leg">Leg X-ray</option>
                            </select>

                            <label htmlFor="fracture-xray">
                                Select a JPG or PNG X-ray image
                            </label>

                            <input
                                id="fracture-xray"
                                className="chest-file-input"
                                type="file"
                                accept="image/jpeg,image/png"
                                onChange={handleImageChange}
                            />

                            {preview && (
                                <div
                                    style={{
                                        position: "relative",
                                        display: "block",
                                        width: "fit-content",
                                        maxWidth: "100%",
                                        lineHeight: 0,
                                    }}
                                >
                                    <img
                                        className="chest-preview"
                                        src={preview}
                                        alt="Selected X-ray preview"
                                        style={{
                                            display: "block",
                                            width: "100%",
                                            maxWidth: "100%",
                                            height: "auto",
                                        }}
                                        onLoad={(event) => {
                                            const img = event.currentTarget;

                                            setImageSize({
                                                width: img.naturalWidth,
                                                height: img.naturalHeight,
                                            });
                                        }}
                                    />

                                    {result &&
                                        imageSize.width > 0 &&
                                        imageSize.height > 0 && (
                                            <svg
                                                viewBox={`0 0 ${imageSize.width} ${imageSize.height}`}
                                                preserveAspectRatio="none"
                                                style={{
                                                    position: "absolute",
                                                    top: 0,
                                                    left: 0,
                                                    display: "block",
                                                    width: "100%",
                                                    height: "100%",
                                                    overflow: "hidden",
                                                    pointerEvents: "none",
                                                }}
                                                aria-label="Experimental model detection boxes"
                                            >
                                                {result.detections?.map(
                                                    (item, index) => {
                                                        if (
                                                            !item.box ||
                                                            item.box.length !== 4
                                                        ) {
                                                            return null;
                                                        }

                                                        const [
                                                            x1,
                                                            y1,
                                                            x2,
                                                            y2,
                                                        ] = item.box;

                                                        const scale = Math.max(
                                                            imageSize.width,
                                                            imageSize.height
                                                        );

                                                        return (
                                                            <g
                                                                key={`${item.label}-${index}`}
                                                            >
                                                                <rect
                                                                    x={x1}
                                                                    y={y1}
                                                                    width={Math.max(
                                                                        0,
                                                                        x2 - x1
                                                                    )}
                                                                    height={Math.max(
                                                                        0,
                                                                        y2 - y1
                                                                    )}
                                                                    fill="none"
                                                                    stroke="#ff3030"
                                                                    strokeWidth={
                                                                        scale / 300
                                                                    }
                                                                />

                                                                <text
                                                                    x={Math.max(
                                                                        0,
                                                                        x1
                                                                    )}
                                                                    y={Math.max(
                                                                        scale / 35,
                                                                        y1 - scale / 100
                                                                    )}
                                                                    fill="#ffffff"
                                                                    stroke="#b00000"
                                                                    strokeWidth={
                                                                        scale / 500
                                                                    }
                                                                    paintOrder="stroke"
                                                                    fontSize={
                                                                        scale / 35
                                                                    }
                                                                >
                                                                    {item.label}{" "}
                                                                    {(
                                                                        item.confidence *
                                                                        100
                                                                    ).toFixed(1)}
                                                                    %
                                                                </text>
                                                            </g>
                                                        );
                                                    }
                                                )}
                                            </svg>
                                        )}
                                </div>
                            )}

                            <button
                                className="chest-analyze-button"
                                type="submit"
                                disabled={!image || loading}
                            >
                                {loading
                                    ? "Analyzing..."
                                    : "Detect Fracture"}
                            </button>
                        </form>

                        {error && (
                            <p className="chest-error" role="alert">
                                {error}
                            </p>
                        )}
                    </section>

                    {result && (
                        <section
                            className="chest-results"
                            aria-live="polite"
                        >
                            <h2>Detection Results</h2>

                            {result.detections?.length > 0 ? (
                                <div className="chest-findings-grid">
                                    {result.detections.map(
                                        (item, index) => (
                                            <article
                                                className="chest-finding-card"
                                                key={`${item.label}-${index}`}
                                            >
                                                <h3>{item.label}</h3>

                                                <p className="chest-score">
                                                    {(
                                                        item.confidence * 100
                                                    ).toFixed(2)}
                                                    %
                                                </p>

                                                <p className="chest-score-label">
                                                    Model confidence score
                                                </p>

                                                <p>
                                                    Bounding box:{" "}
                                                    {item.box?.join(", ")}
                                                </p>
                                            </article>
                                        )
                                    )}
                                </div>
                            ) : (
                                <p>
                                    No fracture was detected by this
                                    experimental model. This does not rule
                                    out a fracture.
                                </p>
                            )}

                            <div className="chest-disclaimer">
                                <strong>
                                    Important Medical Disclaimer
                                </strong>
                                <p>{result.disclaimer}</p>
                                <p>
                                    This model is experimental and has not
                                    been clinically validated. Do not use
                                    its output to diagnose an injury or
                                    guide treatment. Consult a qualified
                                    healthcare professional.
                                </p>
                            </div>
                        </section>
                    )}

                    <p className="chest-footer-note">
                        Educational prototype only. A negative result does
                        not rule out a fracture.
                    </p>
                </div>
            </main>
        </div>
    );
}

export default FractureDetection;
