// 角色進入畫面（RoleEntryView；FR-001、FR-002、FR-019；AC-008）。

import { request, showError } from "./api_client.js";
import { init, setToken } from "./tab_identity.js";

const teacherButton = document.getElementById("choose-teacher");
const studentButton = document.getElementById("choose-student");
const teacherForm = document.getElementById("teacher-form");
const passcodeInput = document.getElementById("passcode");
const errorBox = document.getElementById("error");

async function enterAsTeacher(event) {
  event.preventDefault();
  showError(errorBox, null);
  const result = await request("POST", "/api/sessions/teacher", { passcode: passcodeInput.value });
  if (!result.ok) {
    showError(errorBox, result.error);
    passcodeInput.select();
    return;
  }
  setToken(result.data.token);
  window.location.assign("/teacher");
}

async function enterAsStudent() {
  showError(errorBox, null);
  studentButton.disabled = true;
  const result = await request("POST", "/api/sessions/student");
  studentButton.disabled = false;
  if (!result.ok) {
    showError(errorBox, result.error);
    return;
  }
  setToken(result.data.token);
  window.location.assign("/student");
}

// 模組載入時就同步綁定事件：若等到 init() 之後才綁，期間送出表單會變成瀏覽器原生的 GET 送出，
// 把通行碼放進網址與伺服器 log（憲章原則 II）。
teacherButton.addEventListener("click", () => {
  teacherForm.hidden = false;
  passcodeInput.focus();
});
teacherForm.addEventListener("submit", enterAsTeacher);
studentButton.addEventListener("click", enterAsStudent);

init();
