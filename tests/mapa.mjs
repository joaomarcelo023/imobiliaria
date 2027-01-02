import assert from 'node:assert/strict'
globalThis.window={}
await import('../static/geo/base.js')
const {metros}=window.GeoNV
const a={lat:-22,lng:-42}
for(const d of [0,100,249.9999,250,250.0001,480,500,510,1000,20000]){
 const b={lat:a.lat+d*180/(Math.PI*6371000),lng:a.lng}
 assert.ok(Math.abs(metros(a,b)-d)<1e-6)
 assert.ok(Math.abs(metros(a,b)-metros(b,a))<1e-6)
}
for(const b of [null,{lat:Infinity,lng:1},{lat:91,lng:2},{lat:-2,lng:NaN},{lat:null,lng:-42}])assert.throws(()=>metros(a,b))
console.log('Distâncias JS verificadas, tolerância 0,000001 m.')

