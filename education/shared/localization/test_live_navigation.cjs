const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const base = path.resolve(__dirname, "../..");
const js = fs.readFileSync(path.join(base, "shared/assets/study-language.js"), "utf8");

for (const programme of ["dyeo", "telangana-history-geography"]) {
    const route = "/education/"+programme+"/day-01/";
    test(programme + ": section-context language switching on real day pages", () => {
        const links = [route, route+"te/"].map(url=>({
            dataset:{ggLanguagePage:url}, href:url,
            addEventListener(k, v) { this[k]=v; }
        }));
        const listeners={};
        const window={scrollY:0, getComputedStyle:()=>({scrollMarginTop:"160px"}),
            addEventListener(k,v){listeners[k]=v;}};
        const parts = [350,1100,2200].map((offset,i)=>({id:"part-"+(i+1), getBoundingClientRect:()=>({top:offset-window.scrollY})}));
        const toolbar={getBoundingClientRect:()=>({bottom:75}),querySelectorAll:()=>links};
        vm.runInNewContext(js,{document:{querySelector:()=>toolbar,querySelectorAll:()=>parts},window});
        assert.deepEqual(links.map(x=>x.href),[route,route+"te/"]);
        window.scrollY=940; listeners.scroll();
        assert.deepEqual(links.map(x=>x.href),[route+"#part-2",route+"te/#part-2"]);
        window.scrollY=2090;links[0].click();
        assert.deepEqual(links.map(x=>x.href),[route+"#part-3",route+"te/#part-3"]);
        window.scrollY=0; listeners.pageshow();
        assert.deepEqual(links.map(x=>x.href),[route,route+"te/"]);
    });
    test(programme + ": dashboard day visibility and section context", () => {
        const page=fs.readFileSync(path.join(base,programme,"index.html"),"utf8");
        const code=page.match(/const languageBar=document\.getElementById\("gg-dashboard-language"\);[\s\S]*?(?=\s*dayButtons\.forEach)/)[0];
        const anchors=[route,route+"te/"].map((url,i)=>({lang:i===0?"en":"te",dataset:{ggLanguagePage:url}, href:url}));
        const label={textContent:""};
        const nav={hidden:false,dataset:{ggLanguageDays:"1,3",ggProgrammePath:"/education/"+programme+"/"},querySelectorAll:()=>anchors,querySelector:()=>label};
        const sandbox={document:{getElementById:()=>nav},selectedDay:1,selectedSection:"mcq-practice",
            readingProjection:{tabs:{"mcq-practice":["q"]}},
            dayData:{parts:[{number:1,subsections:[{blocks:[{id:"intro"}]}]},{number:3,subsections:[{blocks:[{id:"q"}]}]}]}};
        vm.runInNewContext("(()=>{"+code+"})()",sandbox);
        assert.equal(nav.hidden,false);
        assert.deepEqual(anchors.map(a=>a.href),[route+"#part-3",route+"te/#part-3"]);
        sandbox.selectedDay=2;vm.runInNewContext("(()=>{"+code+"})()",sandbox);assert.equal(nav.hidden,true);
        sandbox.selectedDay=3;vm.runInNewContext("(()=>{"+code+"})()",sandbox);assert.equal(nav.hidden,false);
        assert.equal(anchors[0].href,route.replace("day-01","day-03")+"#part-3");
        assert.equal(anchors[1].href,route.replace("day-01","day-03")+"te/#part-3");
        assert.equal(label.textContent,"Language · Day 03");
        sandbox.selectedDay=1;sandbox.dayData=null;vm.runInNewContext("(()=>{"+code+"})()",sandbox);
        assert.equal(nav.hidden,false);
        assert.deepEqual(anchors.map(a=>a.href),[route,route+"te/"]);
    });
}

test("actual shared production Top button works in both languages", () => {
    const navigation=fs.readFileSync(path.join(base,"shared/assets/study-navigation.js"),"utf8");
    const handlers={}, events={};
    const top={hidden:true,addEventListener:(k,v)=>handlers[k]=v};
    let reduced=false, focused=false;
    const heading={setAttribute(k,v){assert.equal(k,"tabindex");assert.equal(v,"-1");},focus(v){focused=v.preventScroll;}};
    const window={scrollY:0, addEventListener:(k,v)=>events[k]=v,
        matchMedia:()=>({matches:reduced}),scrollTo(v){this.last=v;}};
    const document={getElementById:id=>id==="gg-back-to-top"?top:null,querySelector:()=>heading};
    // Existing assertion-reading helper does not need to load for this DOM test.
    vm.runInNewContext(navigation,{document,window,GyanGemAssertionRules:{}});
    assert.equal(top.hidden,true);
    window.scrollY=500;events.scroll();assert.equal(top.hidden,false);
    handlers.click();assert.equal(window.last.top,0);assert.equal(window.last.behavior,"smooth");assert.equal(focused,true);
    reduced=true;handlers.click();assert.equal(window.last.behavior,"auto");
    window.scrollY=0;events.pageshow();assert.equal(top.hidden,true);
});
