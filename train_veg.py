"""Train the vegetable leaf model.  Use:  python train_veg.py PATH_TO_DATASET
Every folder that holds images becomes one class, so names should show the vegetable and disease."""
import json, os, pathlib, random, sys
import tensorflow as tf
from tensorflow.keras import layers

root = pathlib.Path(sys.argv[1])
files = [p for p in root.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")
         and "aug" not in str(p.relative_to(root)).lower()]  # augmented copies would inflate the score
label = lambda p: " - ".join(p.parent.relative_to(root).parts)
classes = sorted({label(p) for p in files})
print(len(files), "images,", len(classes), "classes:", classes)

random.seed(42)
split = {"train": [], "val": [], "test": []}
for name in classes:  # 70 / 15 / 15 split inside every class
    group = sorted(p for p in files if label(p) == name)
    random.shuffle(group)
    n = len(group)
    for key, part in zip(split, (group[:int(n * .7)], group[int(n * .7):int(n * .85)], group[int(n * .85):])):
        split[key] += part

def load(path, y):
    img = tf.io.decode_image(tf.io.read_file(path), channels=3, expand_animations=False)
    return tf.image.resize(img, (224, 224)), y

def dataset(items, shuffle=False):
    ds = tf.data.Dataset.from_tensor_slices(([str(p) for p in items], [classes.index(label(p)) for p in items]))
    if shuffle:
        ds = ds.shuffle(len(items))
    return ds.map(load, num_parallel_calls=tf.data.AUTOTUNE).batch(32).prefetch(tf.data.AUTOTUNE)

train, val, test = dataset(split["train"], True), dataset(split["val"]), dataset(split["test"])

base = tf.keras.applications.MobileNetV2(input_shape=(224, 224, 3), include_top=False, weights="imagenet")
base.trainable = False
inputs = tf.keras.Input((224, 224, 3))
x = layers.RandomFlip("horizontal")(inputs)
x = layers.RandomRotation(0.1)(x)
x = layers.Rescaling(1 / 127.5, offset=-1)(x)
x = base(x, training=False)
x = layers.Dropout(0.3)(layers.GlobalAveragePooling2D()(x))
model = tf.keras.Model(inputs, layers.Dense(len(classes), activation="softmax")(x))
stop = tf.keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True)

model.compile("adam", "sparse_categorical_crossentropy", metrics=["accuracy"])
model.fit(train, validation_data=val, epochs=10, callbacks=[stop])

base.trainable = True  # fine-tune the last layers
for layer in base.layers[:-30]:
    layer.trainable = False
model.compile(tf.keras.optimizers.Adam(1e-5), "sparse_categorical_crossentropy", metrics=["accuracy"])
model.fit(train, validation_data=val, epochs=5, callbacks=[stop])

print("Test accuracy:", model.evaluate(test)[1])
os.makedirs("models", exist_ok=True)
model.save("models/veg_model.keras")
with open("models/veg_classes.json", "w") as f:
    json.dump(classes, f)
if os.path.isdir("/content/drive/MyDrive"):  # keep a copy that survives the Colab session
    import shutil
    shutil.copy("models/veg_model.keras", "/content/drive/MyDrive/")
    shutil.copy("models/veg_classes.json", "/content/drive/MyDrive/")
    print("Model copied to Google Drive")
