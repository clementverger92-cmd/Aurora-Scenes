// Déformation d'un rectangle 1280x720 vers un quadrilatère (matrice CSS 3D)
const BASE_W=1280,BASE_H=720;
function rectQuad(i){return [[i.x,i.y],[i.x+i.w,i.y],[i.x+i.w,i.y+i.h],[i.x,i.y+i.h]]}
function _adj(m){return[m[4]*m[8]-m[5]*m[7],m[2]*m[7]-m[1]*m[8],m[1]*m[5]-m[2]*m[4],m[5]*m[6]-m[3]*m[8],m[0]*m[8]-m[2]*m[6],m[2]*m[3]-m[0]*m[5],m[3]*m[7]-m[4]*m[6],m[1]*m[6]-m[0]*m[7],m[0]*m[4]-m[1]*m[3]]}
function _mm(a,b){const c=Array(9);for(let i=0;i<3;i++)for(let j=0;j<3;j++){let s=0;for(let k=0;k<3;k++)s+=a[3*i+k]*b[3*k+j];c[3*i+j]=s}return c}
function _mv(m,v){return[m[0]*v[0]+m[1]*v[1]+m[2]*v[2],m[3]*v[0]+m[4]*v[1]+m[5]*v[2],m[6]*v[0]+m[7]*v[1]+m[8]*v[2]]}
function _basis(p){const m=[p[0],p[2],p[4],p[1],p[3],p[5],1,1,1],v=_mv(_adj(m),[p[6],p[7],1]);return _mm(m,[v[0],0,0,0,v[1],0,0,0,v[2]])}
function quadTransform(w,h,q){
  const s=[0,0,w,0,w,h,0,h],d=[q[0][0],q[0][1],q[1][0],q[1][1],q[2][0],q[2][1],q[3][0],q[3][1]];
  const t=_mm(_basis(d),_adj(_basis(s)));for(let i=0;i<9;i++)t[i]/=t[8];
  return `matrix3d(${t[0]},${t[3]},0,${t[6]},${t[1]},${t[4]},0,${t[7]},0,0,1,0,${t[2]},${t[5]},0,${t[8]})`;
}
// quad en % de la scène ; W,H = taille en pixels de la scène affichée
function placeQuad(el,quad,W,H){
  el.style.transform=quadTransform(BASE_W,BASE_H,quad.map(p=>[p[0]*W/100,p[1]*H/100]));
}
