const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname,"../assets/privacy-preferences.js"),"utf8");
function setup(storageFails = false, stored = null) {
  function element() {
    return { disabled: true, listeners: {}, attrs: {}, addEventListener(k,v){this.listeners[k]=v}, setAttribute(k,v){this.attrs[k]=v} };
  }
  const elements = {"gg-prefs-show":element(),"gg-prefs-hide":element(),"gg-prefs-status":element()};
  const window = {localStorage:{getItem(){if(storageFails)throw Error();return stored},setItem(k,v){if(storageFails)throw Error();stored=v}},addEventListener(){}};
  vm.runInNewContext(script,{window, document:{getElementById:id=>elements[id]}});
  return {elements,window,stored:()=>stored};
}
test("reversible contextual display preference, not Google advertising consent",()=>{
  const {elements,window,stored} = setup();
  const show=elements["gg-prefs-show"], hide=elements["gg-prefs-hide"];
  assert.equal(show.attrs["aria-pressed"],"true");
  hide.listeners.click();
  assert.equal(stored(),"hide");
  assert.equal(hide.attrs["aria-pressed"],"true");
  show.listeners.click();
  assert.equal(stored(),"show");
  assert.equal(window.GyanGemConsent,undefined);
});
test("storage unavailable: honest status and disabled controls",()=>{
  const {elements}=setup(true);
  assert.equal(elements["gg-prefs-show"].disabled,true);
  assert.match(elements["gg-prefs-status"].textContent,/unavailable/);
});
