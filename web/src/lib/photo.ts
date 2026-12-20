// A phone photo (5-15 MB) as a smaller JPEG data URL, so it fits the API's request limit. Used by Pantry and "check my dish".
const MAX_SIDE = 1280   // big enough to read packet labels, small enough to send (well under 3 MB)

export async function toJpeg(file: File): Promise<string> {
  const img = await createImageBitmap(file)
  return draw(img, img.width, img.height)
}

/** What a live camera view shows now. */
export const frameJpeg = (video: HTMLVideoElement) => draw(video, video.videoWidth, video.videoHeight)

function draw(img: CanvasImageSource, width: number, height: number): string {
  const k = Math.min(1, MAX_SIDE / Math.max(width, height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(width * k)
  canvas.height = Math.round(height * k)
  canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL('image/jpeg', 0.82)
}

/** The base64 part of a data URL. */
export const base64Of = (dataUrl: string) => dataUrl.slice(dataUrl.indexOf(',') + 1)
