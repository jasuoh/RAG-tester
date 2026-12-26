import { type DragEvent, useState } from "react";
import { useUpload } from "../api/client";
import { Facts } from "./Facts";
import { Problem } from "./ui";

const FILES: { name: string; keys: string[]; missing: string; fine?: boolean }[] = [
  { name: "vLLM 0.10.1", keys: ["corpus"], missing: "Not found, will be downloaded from GitHub", fine: true },
  {
    name: "Public questions",
    keys: ["docs_unanswered", "docs_answered", "code_unanswered", "code_answered"],
    missing: "Not all found, so the verdict stays incomplete",
  },
  { name: "Moulinette", keys: ["moulinette"], missing: "Not found, we calculate recall" },
];

const found = (files: Record<string, boolean>, keys: string[]) => keys.every((key) => files[key]);

/** Whether nothing is missing that a student should add. */
export const filesFound = (files: Record<string, boolean>) => FILES.every(({ keys, fine }) => fine || found(files, keys));

/** Shows which of 42's files were found and takes the missing ones. */
export function DataFiles({ files }: { files: Record<string, boolean> }) {
  const upload = useUpload();
  const [over, setOver] = useState(false);
  const items = FILES.map(({ name, keys, missing, fine }) => {
    const here = found(files, keys);
    return { ok: here || fine === true, name, text: here ? "Found" : missing };
  });

  const send = (list: FileList | null) => {
    if (list?.length && !upload.isPending) upload.mutate([...list]);
  };
  const drag = (event: DragEvent, active: boolean) => {
    event.preventDefault();
    setOver(active);
  };

  return (
    <>
      <Facts items={items} />
      {Object.values(files).includes(false) && (
        <label
          onDragOver={(event) => drag(event, true)}
          onDragLeave={(event) => drag(event, false)}
          onDrop={(event) => {
            drag(event, false);
            send(event.dataTransfer.files);
          }}
          className={`mt-3 block cursor-pointer rounded-lg px-4 py-3.5 has-focus-visible:outline-2 has-focus-visible:outline-accent ${over ? "bg-selected" : "outline-1 -outline-offset-1 outline-dashed outline-mute/60 hover:bg-selected"}`}
        >
          <b className="block font-semibold">{upload.isPending ? "Adding files" : "Add files from 42"}</b>
          <span className="text-[14.5px] text-mute">Drop or choose the zip files as you got them. They stay on this PC.</span>
          <input
            type="file"
            multiple
            className="sr-only"
            disabled={upload.isPending}
            onChange={(event) => {
              send(event.target.files);
              event.target.value = "";
            }}
          />
        </label>
      )}
      <div className="mt-2 grid gap-1 empty:hidden">
        {upload.data?.map((problem) => <Problem key={problem}>{problem}</Problem>)}
      </div>
    </>
  );
}
