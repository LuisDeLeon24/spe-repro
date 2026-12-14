// Gradio supplies the HTML component's root as element.
const select = element.querySelector("select");
const modes = [...element.querySelectorAll(".mode button")];
const keys = [...element.querySelectorAll(".legend button")];
const rows = [...element.querySelectorAll(".agent")];
const readout = element.querySelector(".readout");
const counts = new Intl.NumberFormat("en-US");
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });
let shares = false;
let selected = 0;

function draw() {
  const view = JSON.parse(select.selectedOptions[0].dataset.view);
  const totals = view.series.map(row => row.counts.reduce((sum, n) => sum + n, 0));
  const max = Math.max(...totals);
  const available = totals.every(n => n > 0);
  const context = element.querySelector(".context");
  context.textContent = view.note + "  ·  Codex CLI ÷ SPELL  ";
  const ratio = document.createElement("strong");
  ratio.textContent = view.ratio;
  context.append(ratio);

  modes.forEach((button, i) => {
    button.disabled = !available;
    button.setAttribute("aria-pressed", shares === (i === 1));
  });
  keys.forEach((button, i) => {
    button.disabled = !available;
    button.setAttribute("aria-pressed", available && selected === i);
  });

  readout.replaceChildren();
  if (!available) readout.textContent = "Token counts and shares are unavailable for this task.";
  rows.forEach((row, i) => {
    const { status, counts: values } = view.series[i];
    const name = row.querySelector("strong").textContent;
    const total = totals[i];
    row.querySelector(".status").textContent = status;
    row.querySelector("b").textContent = total ? counts.format(total) + " tokens" : "No data";
    const bar = row.querySelector(".track");
    const descriptions = [];
    bar.querySelectorAll("i").forEach((segment, j) => {
      const scale = shares ? total : max;
      segment.style.width = scale ? (values[j] / scale) * 100 + "%" : "0";
      const label = keys[j].textContent;
      const amount = counts.format(values[j]);
      const share = total ? percent.format(values[j] / total) : "";
      segment.title = total ? label + " · " + amount + " (" + share + ")" : "";
      descriptions.push(segment.title);
      if (available && j === selected) {
        const item = document.createElement("span");
        const number = document.createElement("strong");
        number.textContent = amount;
        item.append(name + " ", number, " (" + share + ")");
        readout.append(item);
      }
    });
    bar.setAttribute("aria-label", name + " · " + (total ? descriptions.join(", ") : "No data"));
  });
}

select.addEventListener("change", draw);
modes.forEach((button, i) => button.addEventListener("click", () => {
  shares = i === 1;
  draw();
}));
keys.forEach((button, i) => button.addEventListener("click", () => {
  selected = i;
  draw();
}));
rows.forEach(row => row.querySelectorAll(".track i").forEach((segment, i) => {
  segment.addEventListener("click", () => keys[i].click());
}));

const details = element.querySelector("details");
element.addEventListener("click", event => {
  if (!details.contains(event.target)) details.open = false;
});
element.addEventListener("keydown", event => {
  if (event.key === "Escape" && details.open) {
    details.open = false;
    details.querySelector("summary").focus();
  }
});
draw();
