// certUtils.js
export function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Failed to read file"));
    reader.onload = () => {
      // result is like "data:application/x-pkcs12;base64,AAAA..."
      const base64 = String(reader.result).split(",")[1];
      resolve(base64);
    };
    reader.readAsDataURL(file);
  });
}
