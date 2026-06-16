export function fmtSize(x){return x<1024?x+" B":x<1048576?(x/1024).toFixed(1)+" KB":(x/1048576).toFixed(1)+" MB"}
