// Copyright TECNO BROS Studios
// Extra scene queries for the arm64 physx-jni 2.5.1 bindings.
#include <jni.h>
#include <PxScene.h>
#include <PxConstraint.h>

#include <new>
#include <stdint.h>
#include <stdlib.h>

namespace {
using namespace physx;

// Only the array owns memory. Scene objects and the pointers returned by begin()
// are borrowed. Keep the 64-bit PxArray layout without using the SDK allocator.
struct ConstraintArray {
    PxConstraint** data;
    PxU32 size;
    PxU32 capacity;
};

static_assert(sizeof(void*) == 8 && sizeof(ConstraintArray) == 16);

jlong fail(JNIEnv* env, const char* type, const char* message) {
    jclass exception = env->FindClass(type);
    if (exception) env->ThrowNew(exception, message);
    return 0;
}

bool validPointer(JNIEnv* env, jlong address, size_t alignment) {
    if (!address) {
        fail(env, "java/lang/NullPointerException", "Null PhysX debug pointer");
        return false;
    }
    if (static_cast<uintptr_t>(address) % alignment) {
        fail(env, "java/lang/IllegalArgumentException", "Misaligned PhysX debug pointer");
        return false;
    }
    return true;
}

template<typename T>
T* checked(JNIEnv* env, jlong address) {
    return validPointer(env, address, alignof(T)) ? reinterpret_cast<T*>(address) : nullptr;
}

bool validRange(JNIEnv* env, jint count, jint start) {
    if (count >= 0 && start >= 0) return true;
    fail(env, "java/lang/IllegalArgumentException", "Negative PhysX scene range");
    return false;
}

jlong constraintActor(JNIEnv* env, jlong address, bool second) {
    auto* constraint = checked<PxConstraint>(env, address);
    if (!constraint) return 0;
    PxRigidActor* firstActor = nullptr;
    PxRigidActor* secondActor = nullptr;
    constraint->getActors(firstActor, secondActor);
    // A joint attached to the world legitimately has a null endpoint.
    return reinterpret_cast<jlong>(second ? secondActor : firstActor);
}
} // namespace

extern "C" {

JNIEXPORT jint JNICALL Java_physx_physics_PxScene__1getActors(
        JNIEnv* env, jclass, jlong scene, jlong types, jlong buffer, jint count, jint start) {
    auto* world = checked<physx::PxScene>(env, scene);
    if (!world || !validRange(env, count, start) || !count) return 0;
    auto* flags = checked<physx::PxActorTypeFlags>(env, types);
    if (!flags) return 0;
    // The AAR owns this PxArray_PxActorPtr and passes its data, not its header.
    auto** actors = checked<physx::PxActor*>(env, buffer);
    if (!actors) return 0;
    return world->getActors(*flags, actors, count, start);
}

JNIEXPORT jint JNICALL Java_physx_physics_PxScene__1getConstraints(
        JNIEnv* env, jclass, jlong scene, jlong buffer, jint count, jint start) {
    auto* world = checked<physx::PxScene>(env, scene);
    if (!world || !validRange(env, count, start) || !count) return 0;
    auto** constraints = checked<physx::PxConstraint*>(env, buffer);
    if (!constraints) return 0;
    // DebugRenderer passes begin() from the bridge's sized constructor below.
    const auto* array = reinterpret_cast<const ConstraintArray*>(constraints) - 1;
    if (array->data != constraints || static_cast<physx::PxU32>(count) > array->size) {
        fail(env, "java/lang/IndexOutOfBoundsException", "Constraint buffer too small");
        return 0;
    }
    return world->getConstraints(constraints, count, start);
}

JNIEXPORT jint JNICALL Java_physx_support_PxConstraintPtr__1_1sizeOf(JNIEnv*, jclass) {
    return sizeof(physx::PxConstraint*);
}

JNIEXPORT jint JNICALL Java_physx_support_PxArray_1PxConstraintPtr__1_1sizeOf(JNIEnv*, jclass) {
    return sizeof(ConstraintArray);
}

JNIEXPORT jlong JNICALL Java_physx_support_PxArray_1PxConstraintPtr__1PxArray_1PxConstraintPtr__I(
        JNIEnv* env, jclass, jint size) {
    if (size < 0) {
        return fail(env, "java/lang/NegativeArraySizeException", "Negative constraint count");
    }
    // PxArray(n) constructs n null pointers. A positive jint fits this calculation on arm64.
    const auto n = static_cast<physx::PxU32>(size);
    void* memory = calloc(1, sizeof(ConstraintArray) + n * sizeof(physx::PxConstraint*));
    if (!memory) return fail(env, "java/lang/OutOfMemoryError", "PhysX constraint array");
    auto* array = new (memory) ConstraintArray{nullptr, n, n};
    if (n) array->data = new (array + 1) physx::PxConstraint*[n]();
    return reinterpret_cast<jlong>(array);
}

JNIEXPORT jlong JNICALL Java_physx_support_PxArray_1PxConstraintPtr__1begin(
        JNIEnv* env, jclass, jlong address) {
    auto* array = checked<ConstraintArray>(env, address);
    return array ? reinterpret_cast<jlong>(array->data) : 0;
}

JNIEXPORT jlong JNICALL Java_physx_support_PxArray_1PxConstraintPtr__1get(
        JNIEnv* env, jclass, jlong address, jint index) {
    auto* array = checked<ConstraintArray>(env, address);
    if (!array) return 0;
    if (static_cast<physx::PxU32>(index) >= array->size) {
        return fail(env, "java/lang/IndexOutOfBoundsException", "PhysX constraint index");
    }
    return reinterpret_cast<jlong>(array->data[index]);
}

JNIEXPORT jlong JNICALL Java_physx_support_PxArray_1PxConstraintPtr__1delete_1native_1instance(
        JNIEnv* env, jclass, jlong address) {
    if (address) free(checked<ConstraintArray>(env, address));
    return 0;
}

JNIEXPORT jlong JNICALL Java_physx_support_SupportFunctions__1PxConstraint_1getActor0(
        JNIEnv* env, jclass, jlong constraint) {
    return constraintActor(env, constraint, false);
}

JNIEXPORT jlong JNICALL Java_physx_support_SupportFunctions__1PxConstraint_1getActor1(
        JNIEnv* env, jclass, jlong constraint) {
    return constraintActor(env, constraint, true);
}

JNIEXPORT jlong JNICALL Java_physx_support_SupportFunctions__1PxConstraint_1getExternalReference(
        JNIEnv* env, jclass, jlong address, jlong typeSlot) {
    auto* constraint = checked<physx::PxConstraint>(env, address);
    if (!constraint) return 0;
    // NativeArrayHelpers.voidToU32Ptr returns a thread-local slot holding the output pointer.
    auto** slot = checked<physx::PxU32*>(env, typeSlot);
    if (!slot || !validPointer(env, reinterpret_cast<jlong>(*slot), alignof(physx::PxU32))) return 0;
    return reinterpret_cast<jlong>(constraint->getExternalReference(**slot));
}

} // extern "C"
