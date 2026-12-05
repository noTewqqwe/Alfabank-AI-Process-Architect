import type {AIResult, Analysis, Comparison, FieldError, Process, Scenario} from './types';
export class ApiError extends Error {constructor(public errors:FieldError[]){super(errors.map(e=>e.message).join('; '))}}
async function request<T>(path:string, body?:unknown):Promise<T>{
  let response:Response;
  try {response=await fetch('/api'+path,body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
  catch {throw new ApiError([{path:'Сервер',message:'Не удалось подключиться к API. Запустите FastAPI на порту 8000.'}]);}
  const data=await response.json();
  if(!response.ok) throw new ApiError(data.errors??[{path:'$',message:'Ошибка сервера'}]);
  return data;
}
export const api={examples:()=>request<{process_id:string;name:string}[]>('/examples'),example:(id:string)=>request<Process>('/examples/'+encodeURIComponent(id)),sampleScenario:()=>request<Scenario>('/example-scenario'),analyze:(p:unknown)=>request<Analysis>('/processes/analyze',p),refine:(process:Process,step_id:string)=>request<AIResult>('/processes/analyze-ai',{process,step_id}),compare:(process:Process,scenario:Scenario)=>request<Comparison>('/scenarios/compare',{process,scenario})};
