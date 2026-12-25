// Clicking the toolbar icon opens the side panel (it stays open while the long agent loop runs,
// unlike a popup which closes as soon as you click elsewhere).
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(console.error);
