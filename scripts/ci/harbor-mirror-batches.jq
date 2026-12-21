# Require a nonempty ordered set of distinct indexes into this exact catalog.
def harbor_selection($selected):
  .images as $items
  | if ($items | type == "array" and length > 0 and length <= 1000)
       and ($selected | type == "array" and length > 0 and . == unique)
       and all($selected[]; type == "number" and . == floor and . >= 0 and . < ($items | length)) then
      {images: [$selected[] | $items[.]]}
    else
      error("Invalid Harbor verification selection")
    end;

# Spread full pulls across batches of at most seven images.
def harbor_batch_count:
  .images
  | if type != "array" or length < 1 or length > 1000 then
      error("Invalid Harbor mirror inventory size")
    else
      (length / 7 | ceil)
    end;

def harbor_batches:
  [range(harbor_batch_count)];

def harbor_batch_sources($batch):
  harbor_batch_count as $count
  | if $batch >= 0 and $batch < $count then
      .images | to_entries[] | select(.key % $count == $batch) | .value.source
    else
      error("Invalid Harbor mirror batch")
    end;
