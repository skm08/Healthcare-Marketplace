export type Role = 'patient' | 'doctor' | 'center';
export interface User {id:number;email:string;full_name:string;role:Role;phone:string;district:string;address:string;date_of_birth:string|null;gender:string;avatar:string|null;email_verified:boolean}
export interface Provider {id:number;user:number;name:string;role:Role;verification:string;title:string;specialty:string;bmdc:string;biography:string;qualifications:string;languages:string;district:string;address:string;avatar:string|null;phone:string;average_rating:number|null;review_count:number;}
export interface Page<T> {count:number;next:string|null;previous:string|null;results:T[]}
export type Row = {id:number;[key:string]:unknown};
export interface Chamber extends Row {provider:number;name:string;address:string;district:string;fee:string;duration_minutes:number;active:boolean}
export interface DiagnosticTest extends Row {provider:number;name:string;category:string;description:string;price:string;turnaround_hours:number;preparation:string;available:boolean;requires_sample:boolean}
export interface Post extends Row {author:number;author_name:string;author_role:Role;verified:boolean;text:string;image:string|null;created_at:string;status:string}
