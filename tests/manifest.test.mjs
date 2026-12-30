import test from 'node:test';import assert from 'node:assert/strict';import{readFileSync}from'node:fs';
import {pages} from '../scripts/site-pages.mjs';
const read=p=>JSON.parse(readFileSync(new URL(p,import.meta.url),'utf8').replace(/^\uFEFF/,''));
test('各页面品牌标识使用有出处的游戏官方素材',()=>{const asset=readFileSync(new URL('../dist/assets/wcfhl-mark.png',import.meta.url));assert.equal(asset.subarray(0,8).toString('hex'),'89504e470d0a1a0a');for(const {outputFile} of pages)assert.ok(readFileSync(new URL('../dist/'+outputFile,import.meta.url),'utf8').includes('assets/wcfhl-mark.png'))});
test('清单使用新的存储键并提供旧版迁移、导入导出和行编辑',()=>{const app=readFileSync(new URL('../assets/plans.js',import.meta.url),'utf8')+readFileSync(new URL('../assets/reforge.js',import.meta.url),'utf8');for(const token of ['wcfhl-lingqi-todo-v2','wcfhl-lingqi-todo-v1','data-edit-row','data-tick','createObjectURL','function normalize'])assert.ok(app.includes(token),token)});
test('默认名士计划只配置嬴政的踏破套装',()=>{const plan=read('../data/default-plan.json');assert.deepEqual(plan,{name:'嬴政',type:'宝墟',set:'踏破'})});
test('辅灵韵部位词条池标注历史来源与版本范围',()=>{const data=read('../data/gear.json');assert.match(data.sources.wiki,/wiki.biligame/);assert.ok(data.notes.some(n=>n.includes('历史资料')));for(const part of Object.values(data.parts))assert.ok(part.sub.includes('忘川风华')&&part.sub.length>=9)});
test('新灵器图鉴不含历史攻略图片组件',()=>{const html=readFileSync(new URL('../dist/gear/index.html',import.meta.url),'utf8');assert.doesNotMatch(html,/guide-\d{2}\.webp|灵器攻略图集/) });
