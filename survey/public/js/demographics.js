import { saveResponse } from "./storage.js";

let _study, _onComplete;

// ─── Public API ───────────────────────────────────────────────────────────────

export async function initDemographics({ study, onComplete }) {
  _study = study;
  _onComplete = onComplete;

  const config = await fetch("survey_page_content/demographics-config.json").then(r => r.json());

  renderGenderOptions(config.genderOptions);
  renderEducationOptions(config.educationOptions);
  renderRobotScale(config.robotFamiliarityStatements);
  setupSubmit(config.robotFamiliarityStatements);
}

// ─── Internal ─────────────────────────────────────────────────────────────────

function renderGenderOptions(options) {
  const container = document.getElementById("demo-gender-options");
  const textbox = document.getElementById("demo-gender-describe");

  options.forEach(opt => {
    const label = document.createElement("label");
    const id = opt.selfDescribe ? "gender-self-describe-check" : "";
    label.innerHTML = `<input type="checkbox" name="gender" value="${opt.value}" ${id ? `id="${id}"` : ""} /> ${opt.label}`;

    if (opt.selfDescribe) {
      const wrapper = document.createElement("div");
      wrapper.className = "self-describe-group";
      wrapper.appendChild(label);
      wrapper.appendChild(textbox);
      container.appendChild(wrapper);
      label.querySelector("input").addEventListener("change", (e) => {
        textbox.style.display = e.target.checked ? "block" : "none";
      });
    } else {
      container.appendChild(label);
    }
  });
}

function renderEducationOptions(options) {
  const select = document.getElementById("demo-education");
  options.forEach(opt => {
    const option = document.createElement("option");
    option.value = opt.value;
    option.textContent = opt.label;
    select.appendChild(option);
  });
}

const touchedSliders = new Set();

function updateSliderFill(slider) {
  const pct = ((slider.value - slider.min) / (slider.max - slider.min)) * 100;
  const color = slider.classList.contains("untouched") ? "#bbb" : "#b6e2d3";
  slider.style.background = `linear-gradient(to right, ${color} ${pct}%, white ${pct}%)`;
}

function renderRobotScale(statements) {
  const container = document.getElementById("demo-robot-scale");
  container.innerHTML = "";

  statements.forEach((statement, i) => {
    const id = `robot-scale-${i}`;
    const row = document.createElement("div");
    row.className = "scale-row";
    row.innerHTML = `
      <p class="scale-statement">${statement}</p>
      <div class="scale-options">
        <span class="scale-endpoint">Never</span>
        <div class="slider-wrapper">
          <input type="range" id="${id}" min="1" max="7" step="1" value="4" class="scale-slider" />
        </div>
        <span class="scale-endpoint">Always</span>
        <div class="scale-ticks">
          ${[1,2,3,4,5,6,7].map(n => `<span>${n}</span>`).join("")}
        </div>
      </div>
    `;
    container.appendChild(row);

    const slider = row.querySelector(`#${id}`);
    slider.classList.add("untouched");
    updateSliderFill(slider);
    slider.addEventListener("input", () => {
      if (!touchedSliders.has(id)) {
        touchedSliders.add(id);
        slider.classList.remove("untouched");
      }
      updateSliderFill(slider);
      highlightTick(parseInt(slider.value));
    });

    const wrapper = row.querySelector(".slider-wrapper");

    const ticks = [...row.querySelectorAll(".scale-ticks span")];

    function highlightTick(value) {
      ticks.forEach((t, i) => t.classList.toggle("active", i + 1 === value));
    }

    function setValueFromX(clientX) {
      const rect = wrapper.getBoundingClientRect();
      const thumbRadius = 9;
      const usableWidth = rect.width - thumbRadius * 2;
      const x = Math.max(0, Math.min(usableWidth, clientX - rect.left - thumbRadius));
      slider.value = Math.round((x / usableWidth) * 6) + 1;
      slider.dispatchEvent(new Event("input"));
    }

    let dragging = false;
    row.addEventListener("mousedown", (e) => { e.preventDefault(); dragging = true; setValueFromX(e.clientX); });
    window.addEventListener("mousemove", (e) => { if (dragging) setValueFromX(e.clientX); });
    window.addEventListener("mouseup", () => { dragging = false; });
  });
}

function setupSubmit(statements) {
  document.getElementById("demo-submit").addEventListener("click", async () => {
    const age = document.getElementById("demo-age").value;
    const education = document.getElementById("demo-education").value;

    const genderChecked = [...document.querySelectorAll("input[name='gender']:checked")]
      .map(el => el.value);
    const genderDescribe = document.getElementById("demo-gender-describe").value || null;

    const robotFamiliarity = statements.map((statement, i) => {
      const id = `robot-scale-${i}`;
      const slider = document.getElementById(id);
      return { statement, rating: touchedSliders.has(id) ? parseInt(slider.value) : null };
    });

    if (!age || !education || robotFamiliarity.some(r => r.rating === null)) {
      alert("Please complete all fields before submitting.\n\nMake sure to move each slider to indicate your response.");
      return;
    }

    const data = {
      demographics: {
        age: parseInt(age),
        gender: genderChecked,
        genderDescribe,
        education,
        robotFamiliarity,
      },
    };

    const submit = document.getElementById("demo-submit");
    submit.disabled = true;   // a double click must not save the form twice
    try {
      await saveResponse(_study, data);
      _onComplete();
    } catch (err) {
      console.error("Error saving demographics:", err);
      alert("Something went wrong. Please try again.");
      submit.disabled = false;
    }
  });
}
