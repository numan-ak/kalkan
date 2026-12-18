/* Online study settings. `endpoint` is the URL of the Google Apps Script web app that appends each
 * finished session to the researcher's sheet (see apps_script.gs). Leave it empty to test the page:
 * participants then only get the download button. `panel` is where the dashboard demo is served,
 * relative to this page; it must be on the same origin, so the study can see what is done in it. */
window.KALKAN_STUDY = {
  endpoint: "https://script.google.com/macros/s/AKfycbzxbe-kVVMl7sJjy24292NdKKKtmtZ4wOYlIgQH9MrCi3xC--LgtLxfukJr2N3q40DDsA/exec",
  minutes: 20,
  panel: "../panel/",
};
