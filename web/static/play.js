"use strict";

const $ = (id) => document.getElementById(id);
const output = $("output"), input = $("input"), form = $("form");
const MAX_NODES = 6000;
const IAC = 255, SB = 250, SE = 240, WILL = 251, WONT = 252, DO = 253, DONT = 254, ECHO = 1;

let socket = null;
let bytes = [];          // an unfinished telnet code
let escape = "";         // an unfinished colour code
let color = 7, bold = false;
let secret = false;      // the game has asked for a password
let tail = "";           // the last text received, to recognise questions
let history = [], place = 0;

/* ---------- showing text ---------- */

function atEnd() {
  return output.scrollHeight - output.scrollTop - output.clientHeight < 40;
}

function toEnd() {
  output.scrollTop = output.scrollHeight;
}

function add(text, className) {
  if (!text) return;
  const span = document.createElement("span");
  if (className) span.className = className;
  span.textContent = text;       // never treated as HTML
  output.append(span);
}

function notice(text) {
  add("\n" + text + "\n", "notice");
  toEnd();
}

function keepShort() {
  while (output.childNodes.length > MAX_NODES) output.firstChild.remove();
}

/* ---------- reading what the game sends ---------- */

/* Takes out telnet codes and returns the text. */
function telnet(data) {
  const all = bytes.concat(Array.from(data));
  let text = "", i = 0;
  bytes = [];
  while (i < all.length) {
    if (all[i] !== IAC) {
      text += String.fromCharCode(all[i++]);
      continue;
    }
    const command = all[i + 1];
    if (command === undefined) break;
    if (command >= WILL && command <= DONT) {
      if (all[i + 2] === undefined) break;
      if (all[i + 2] === ECHO && command === WILL) setSecret(true);
      if (all[i + 2] === ECHO && command === WONT) setSecret(false);
      i += 3;
    } else if (command === SB) {
      let end = i + 2;
      while (end < all.length && !(all[end] === IAC && all[end + 1] === SE)) end++;
      if (end >= all.length) break;
      i = end + 2;
    } else {
      i += 2;
    }
  }
  bytes = all.slice(i);
  return text;
}

function style(codes) {
  for (const code of codes.split(";").map(Number)) {
    if (code === 0) { color = 7; bold = false; }
    else if (code === 1) bold = true;
    else if (code === 22) bold = false;
    else if (code >= 30 && code <= 37) color = code - 30;
    else if (code === 39) color = 7;
    else if (code >= 90 && code <= 97) { color = code - 90; bold = true; }
  }
}

function show(text) {
  const follow = atEnd();
  text = escape + text.replace(/[\r\0\x07]/g, "");
  escape = "";

  let plain = "";
  const flush = () => { add(plain, (bold ? "bold " : "") + "c" + color); plain = ""; };

  for (let i = 0; i < text.length; i++) {
    if (text[i] !== "\x1b") { plain += text[i]; continue; }
    const rest = text.slice(i);
    const code = rest.match(/^\x1b\[([0-9;?]*)([@-~])/);
    if (code) {
      flush();
      if (code[2] === "m") style(code[1]);
      if (code[2] === "J" && code[1] === "2") output.replaceChildren();
      i += code[0].length - 1;
    } else if (/^\x1b(\[[0-9;?]*)?$/.test(rest)) {
      escape = rest;             // the remainder is still on its way
      break;
    } else {
      i++;                       // a two character code
    }
  }
  flush();
  keepShort();
  if (follow) toEnd();

  tail = (tail + text.replace(/\x1b\[[0-9;?]*[@-~]/g, "").replace(/\x1b./g, "")).slice(-300);
  if (/<[^<>\n]*hp [^<>\n]*>\s*$/.test(tail)) $("buttons").hidden = false;
  if (/Display type\?[^\n]*: $/.test(tail) && !input.value) input.value = "ansi";
}

/* ---------- typing ---------- */

function setSecret(on) {
  secret = on;
  input.type = on ? "password" : "text";
  input.value = "";
  $("label").textContent = on ? "Password" : "Command";
}

function send(line) {
  if (!socket || socket.readyState !== WebSocket.OPEN) return;
  socket.send(line);
  add((secret ? "" : line) + "\n", "typed");
  tail = "";
  toEnd();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const line = input.value;
  if (line && !secret && history[history.length - 1] !== line) history.push(line);
  place = history.length;
  input.value = "";
  send(line);
});

input.addEventListener("keydown", (event) => {
  if (secret || (event.key !== "ArrowUp" && event.key !== "ArrowDown")) return;
  event.preventDefault();
  place = Math.max(0, Math.min(history.length, place + (event.key === "ArrowUp" ? -1 : 1)));
  input.value = history[place] || "";
});

$("buttons").addEventListener("click", (event) => {
  const line = event.target.dataset.send;
  if (line && !secret) send(line);
});

/* Clicking the text goes back to typing, unless text is being selected. */
output.addEventListener("click", () => {
  if (matchMedia("(pointer: fine)").matches && !String(getSelection())) input.focus();
});
output.addEventListener("scroll", () => { $("latest").hidden = atEnd(); });
$("latest").addEventListener("click", () => { toEnd(); input.focus(); });
addEventListener("resize", toEnd);

/* ---------- text size: fitted, then three larger ones ---------- */

function setSize(size) {
  document.body.dataset.size = size;
  try { localStorage.setItem("size", size); } catch (error) { /* private browsing */ }
  toEnd();
}

$("size").addEventListener("click", () => {
  const before = getComputedStyle(output).fontSize;
  let size = Number(document.body.dataset.size || 0);
  do {                           // skip sizes that would look the same
    size = (size + 1) % 4;
    setSize(size);
  } while (size !== 0 && parseFloat(getComputedStyle(output).fontSize) <= parseFloat(before));
});

let saved = "0";
try { saved = localStorage.getItem("size") || "0"; } catch (error) { /* private browsing */ }
setSize(/^[0-3]$/.test(saved) ? saved : 0);

/* ---------- connection ---------- */

const reasons = {
  down: "The game isn't answering. It may be starting up; try again in a moment.",
  full: "The game is full right now. Try again later.",
  restarting: "The server is restarting. Try again in a moment.",
};

function connect() {
  let opened = false;
  bytes = []; escape = ""; tail = ""; color = 7; bold = false;
  setSecret(false);
  output.replaceChildren();
  $("status").textContent = "Connecting";
  $("reconnect").hidden = true;
  $("buttons").hidden = true;
  form.hidden = false;

  socket = new WebSocket(new URL("/play", location.href.replace(/^http/, "ws")));
  socket.binaryType = "arraybuffer";
  socket.onopen = () => {
    opened = true;
    $("status").textContent = "Connected";
    input.focus();
  };
  socket.onmessage = (event) => show(telnet(new Uint8Array(event.data)));
  socket.onclose = (event) => {
    $("status").textContent = "Not connected";
    $("buttons").hidden = true;
    form.hidden = true;
    $("reconnect").hidden = false;
    notice(reasons[event.reason]
      || (opened ? "You are no longer connected. Log in again to carry on."
        : "This server can't be reached. Check your connection and try again."));
    $("reconnect").focus();
  };
}

$("reconnect").addEventListener("click", connect);
connect();
