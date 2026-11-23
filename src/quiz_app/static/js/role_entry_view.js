// 角色進入畫面（RoleEntryView；FR-001、FR-002、FR-019；AC-008）。

import { request, showError } from "./api_client.js";
import { init, setToken } from "./tab_identity.js";

const teacherButton = document.getElementById("choose-teacher");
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

async function main() {
  await init();
  teacherButton.addEventListener("click", () => {
    teacherForm.hidden = false;
    passcodeInput.focus();
  });
  teacherForm.addEventListener("submit", enterAsTeacher);
}

main();
