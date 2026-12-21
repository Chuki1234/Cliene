// Cliene opens each of its tabs here first: this page puts its own tab into the window's "Cliene" group
// (making the group if the window has none), then Cliene takes the tab to the page it works on.
// It reads no page and sends nothing anywhere; tabs the user drags into the group are never driven.
const TITLE = "Cliene";
const COLOR = "purple";

// Chrome opens a new tab in the window the user used last, which may not be the one holding the group:
// the tab then moves to the existing "Cliene" group (this window's first, else any), so there is only one.
async function join() {
  const tab = await chrome.tabs.getCurrent();
  if (!tab) throw new Error("no tab");
  const groups = await chrome.tabGroups.query({ title: TITLE });
  const group = groups.find(g => g.windowId === tab.windowId) || groups[0];
  if (group && group.windowId !== tab.windowId) {
    await chrome.tabs.move(tab.id, { windowId: group.windowId, index: -1 });
  }
  const groupId = await chrome.tabs.group(group ? { tabIds: [tab.id], groupId: group.id }
                                                : { tabIds: [tab.id], createProperties: { windowId: tab.windowId } });
  if (!group) await chrome.tabGroups.update(groupId, { title: TITLE, color: COLOR, collapsed: false });
  return groupId;
}

join().then(
  groupId => { document.documentElement.dataset.group = String(groupId); },
  error => {
    document.documentElement.dataset.error = String(error && error.message || error);
    document.getElementById("state").textContent = "Cliene không đưa được tab này vào nhóm.";
  },
);
