const sign_in_btn = document.querySelector("#sign-in-btn");
const sign_up_btn = document.querySelector("#sign-up-btn");
const container = document.querySelector(".container");

sign_up_btn.addEventListener("click", () => {
  container.classList.add("sign-up-mode");
});

sign_in_btn.addEventListener("click", () => {
  container.classList.remove("sign-up-mode");
});

// Add animation delays to form elements for staggered entrance
document.addEventListener("DOMContentLoaded", () => {
  // Animate form elements with a staggered delay
  const animateElements = () => {
    const form = document.querySelector(".sign-in-form");
    const elements = form.querySelectorAll(".title, .input-field, .btn");
    
    elements.forEach((el, index) => {
      el.style.setProperty("--animation-order", index + 1);
    });
  };

  animateElements();

  // Switch between sign in and sign up to trigger animations
  sign_in_btn.addEventListener("click", animateElements);
  sign_up_btn.addEventListener("click", () => {
    setTimeout(() => {
      const form = document.querySelector(".sign-up-form");
      const elements = form.querySelectorAll(".title, .input-field, .btn");
      
      elements.forEach((el, index) => {
        el.style.setProperty("--animation-order", index + 1);
      });
    }, 700); // Wait for the transition
  });
});

// Form validation
const validateForm = (formElement) => {
  let isValid = true;
  const inputs = formElement.querySelectorAll("input[required], select[required]");
  
  inputs.forEach(input => {
    if (!input.value.trim()) {
      isValid = false;
      highlightField(input, true);
    } else {
      highlightField(input, false);
    }
    
    // Email validation
    if (input.type === "email" && input.value.trim()) {
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(input.value.trim())) {
        isValid = false;
        highlightField(input, true);
      }
    }
    
    // Password minimum length
    if (input.type === "password" && input.value.trim()) {
      if (input.value.length < 6) {
        isValid = false;
        highlightField(input, true);
      }
    }
  });
  
  return isValid;
};

const highlightField = (field, isError) => {
  if (isError) {
    field.style.borderBottom = "2px solid #ff3333";
    field.style.backgroundColor = "rgba(255, 51, 51, 0.05)";
  } else {
    field.style.borderBottom = "none";
    field.style.backgroundColor = "#f0f0f0";
  }
};

// Add form validation to both forms
document.querySelector(".sign-in-form").addEventListener("submit", function(e) {
  if (!validateForm(this)) {
    e.preventDefault();
  }
});

document.querySelector(".sign-up-form").addEventListener("submit", function(e) {
  if (!validateForm(this)) {
    e.preventDefault();
  }
});

// Add input focus animations
const inputs = document.querySelectorAll(".input-field input, .input-field select");

inputs.forEach(input => {
  input.addEventListener("focus", () => {
    input.parentElement.style.boxShadow = "0 0 10px rgba(73, 129, 235, 0.5)";
    input.parentElement.style.border = "2px solid #4981eb";
  });
  
  input.addEventListener("blur", () => {
    input.parentElement.style.boxShadow = "none";
    input.parentElement.style.border = "none";
  });
});